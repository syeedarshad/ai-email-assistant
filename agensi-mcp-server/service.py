"""Service layer implementing privacy-gated body screening, drafts, approvals, and duplicate-safe sending."""

import hashlib
import logging
import re
import uuid

from body_screen import screen_body
from gmail_provider import (
    GmailApiMetadataProvider,
    GmailMetadataProvider,
    MockGmailMetadataProvider,
    ProhibitedDataError,
    ProviderConfigurationError,
    ProviderTimeoutError,
    assert_metadata_only_record,
)
from mime_utils import extract_mime_body
from models import (
    ApprovalRecordResponse,
    CreateDraftRequest,
    CreateDraftResponse,
    EditApprovalRequest,
    ListScreenedMetadataRequest,
    ListScreenedMetadataResponse,
    PrepareApprovalRequest,
    ReadScreenedBodyRequest,
    ReadScreenedBodyResponse,
    ScreenedMetadataItem,
    SendApprovedReplyRequest,
    SendApprovedReplyResponse,
    ServerHealthResponse,
    VerifySentRequest,
    VerifySentResponse,
)
from privacy_gate import screen_metadata


# Configure a safe logger that never logs email content.
logger = logging.getLogger("agensi_mcp_server")
logger.addHandler(logging.NullHandler())

EXPOSED_TOOLS: tuple[str, ...] = (
    "server_health",
    "list_screened_metadata",
    "read_screened_body",
    "create_draft",
    "prepare_reply_approval",
    "edit_reply_approval",
    "send_approved_reply",
    "verify_sent",
)

_SECRET_PATTERN = re.compile(
    r"(ya29\.[A-Za-z0-9\-_]+|AIza[A-Za-z0-9\-_]+|sk-[A-Za-z0-9\-_]+|Bearer\s+\S+|"
    r"client_secret[\"']?\s*[:=]\s*[\"']?[^\s\"',}]+)",
    re.IGNORECASE,
)


def sanitize_error_message(message: str) -> str:
    """Strip any accidental token/key substrings before returning an error."""
    return _SECRET_PATTERN.sub("[REDACTED]", message)


def compute_binding_hash(
    message_id: str,
    thread_id: str,
    recipient: str,
    reply_text: str,
    approval_id: str,
) -> str:
    """Bind approval to exact message_id, thread_id, recipient, reply_text, and approval_id."""
    payload = "\x00".join((message_id, thread_id, recipient.casefold(), reply_text, approval_id))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class EmailWorkflowService:
    """Privacy-gated email workflow service (auto-send disabled in Stage 3)."""

    def __init__(self, provider: GmailMetadataProvider | None = None) -> None:
        self._provider = provider or MockGmailMetadataProvider()
        self._approvals: dict[str, dict] = {}
        self._send_ledger: set[tuple[str, str]] = set()
        self._uncertain_attempts: set[str] = set()

    @classmethod
    def from_env(cls, mode: str | None = None) -> "EmailWorkflowService":
        import os

        selected = (mode or os.getenv("AGENSI_MCP_PROVIDER", "mock")).strip().lower()
        if selected == "gmail_api":
            return cls(provider=GmailApiMetadataProvider())
        return cls(provider=MockGmailMetadataProvider())

    def server_health(self) -> dict:
        resp = ServerHealthResponse(
            provider="gmail_api" if self._provider.provider_name == "gmail_api" else "mock",
            gmail_configured=self._provider.is_configured(),
            exposed_tools=list(EXPOSED_TOOLS),
        )
        return resp.model_dump()

    def list_screened_metadata(
        self,
        query: str = "is:unread",
        max_results: int = 10,
    ) -> dict:
        try:
            req = ListScreenedMetadataRequest(query=query, max_results=max_results)
            raw_items = self._provider.list_metadata(
                query=req.query,
                max_results=req.max_results,
            )
            screened_items: list[ScreenedMetadataItem] = []
            for raw in raw_items:
                assert_metadata_only_record(raw)
                decision, reason = screen_metadata(raw.get("sender"), raw.get("subject"))
                screened_items.append(
                    ScreenedMetadataItem(
                        message_id=raw["message_id"],
                        thread_id=raw["thread_id"],
                        sender=raw.get("sender", ""),
                        subject=raw.get("subject", ""),
                        date=raw.get("date", ""),
                        label_ids=list(raw.get("label_ids", [])),
                        screening_decision=decision,
                        screening_reason=reason,
                    )
                )

            logger.info("list_screened_metadata completed: count=%d", len(screened_items))
            resp = ListScreenedMetadataResponse(
                provider="gmail_api" if self._provider.provider_name == "gmail_api" else "mock",
                count=len(screened_items),
                items=screened_items,
            )
            return resp.model_dump()
        except (ValueError, ProhibitedDataError, ProviderConfigurationError) as exc:
            logger.warning("list_screened_metadata rejected: %s", type(exc).__name__)
            raise ValueError(sanitize_error_message(str(exc))) from exc
        except Exception as exc:
            logger.error("list_screened_metadata unexpected error: %s", type(exc).__name__)
            raise RuntimeError("Internal metadata service error.") from exc

    def read_screened_body(self, message_id: str) -> dict:
        """Fetch metadata first; only fetch format='full' if metadata returns ALLOW_METADATA."""
        try:
            req = ReadScreenedBodyRequest(message_id=message_id)

            # 1. Fetch metadata only first (format='metadata') and run metadata gate.
            meta = self._provider.fetch_message_metadata(req.message_id)
            thread_id = str(meta.get("thread_id", ""))
            meta_decision, meta_reason = screen_metadata(
                meta.get("sender"),
                meta.get("subject"),
            )
            if meta_decision in ("BLOCK", "REVIEW"):
                logger.info("read_screened_body blocked at metadata gate: decision=%s", meta_decision)
                return ReadScreenedBodyResponse(
                    message_id=req.message_id,
                    thread_id=thread_id,
                    decision=meta_decision,
                    category=meta_reason,
                    reason=f"Blocked by local metadata gate ({meta_reason}).",
                    has_attachments=False,
                    safe_body=None,
                ).model_dump()

            # 2. Only for ALLOW_METADATA, fetch full message internally for local screening.
            raw_msg = self._provider.fetch_raw_message_for_local_screening(req.message_id)
            thread_id = str(raw_msg.get("thread_id", thread_id))

            # 3. Decode MIME safely locally.
            extracted = extract_mime_body(raw_msg.get("payload"))
            if extracted.decode_error is not None:
                logger.info("read_screened_body failed closed on MIME decode error")
                return ReadScreenedBodyResponse(
                    message_id=req.message_id,
                    thread_id=thread_id,
                    decision="REVIEW",
                    category="malformed_mime",
                    reason=extracted.decode_error,
                    has_attachments=extracted.has_attachments,
                    safe_body=None,
                ).model_dump()

            # 3. Run deterministic local body screening.
            body_res = screen_body(
                extracted.raw_body,
                content_type=extracted.content_type,
            )
            logger.info(
                "read_screened_body screened locally: decision=%s category=%s",
                body_res.decision,
                body_res.category,
            )
            return ReadScreenedBodyResponse(
                message_id=req.message_id,
                thread_id=thread_id,
                decision=body_res.decision,
                category=body_res.category,
                reason=body_res.reason,
                has_attachments=extracted.has_attachments,
                safe_body=body_res.safe_body if body_res.decision == "ALLOW" else None,
            ).model_dump()
        except (ValueError, ProviderConfigurationError) as exc:
            logger.warning("read_screened_body rejected: %s", type(exc).__name__)
            raise ValueError(sanitize_error_message(str(exc))) from exc
        except Exception as exc:
            logger.error("read_screened_body unexpected error: %s", type(exc).__name__)
            raise RuntimeError("Internal body-screening service error.") from exc

    def create_draft(
        self,
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        reply_text: str,
    ) -> dict:
        try:
            req = CreateDraftRequest(
                message_id=message_id,
                thread_id=thread_id,
                recipient=recipient,
                subject=subject,
                reply_text=reply_text,
            )
            draft_id = self._provider.create_draft(
                message_id=req.message_id,
                thread_id=req.thread_id,
                recipient=req.recipient,
                subject=req.subject,
                body_text=req.reply_text,
            )
            logger.info("create_draft completed")
            return CreateDraftResponse(
                draft_id=draft_id,
                message_id=req.message_id,
                thread_id=req.thread_id,
                recipient=req.recipient,
                subject=req.subject,
            ).model_dump()
        except (ValueError, ProviderConfigurationError) as exc:
            raise ValueError(sanitize_error_message(str(exc))) from exc

    def prepare_reply_approval(
        self,
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        reply_text: str,
    ) -> dict:
        req = PrepareApprovalRequest(
            message_id=message_id,
            thread_id=thread_id,
            recipient=recipient,
            subject=subject,
            reply_text=reply_text,
        )
        approval_id = f"apr_{uuid.uuid4().hex[:12]}"
        binding_hash = compute_binding_hash(
            req.message_id,
            req.thread_id,
            req.recipient,
            req.reply_text,
            approval_id,
        )
        record = {
            "approval_id": approval_id,
            "binding_hash": binding_hash,
            "status": "pending",
            "message_id": req.message_id,
            "thread_id": req.thread_id,
            "recipient": req.recipient,
            "subject": req.subject,
            "reply_text": req.reply_text,
        }
        self._approvals[approval_id] = record
        return ApprovalRecordResponse(**record, sent=False).model_dump()

    def edit_reply_approval(self, approval_id: str, new_reply_text: str) -> dict:
        req = EditApprovalRequest(approval_id=approval_id, new_reply_text=new_reply_text)
        old = self._approvals.get(req.approval_id)
        if old is None:
            raise ValueError("Approval record not found.")

        # Invalidate previous approval immediately; editing never sends.
        old["status"] = "void"
        return self.prepare_reply_approval(
            message_id=old["message_id"],
            thread_id=old["thread_id"],
            recipient=old["recipient"],
            subject=old["subject"],
            reply_text=req.new_reply_text,
        )

    def send_approved_reply(
        self,
        approval_id: str,
        message_id: str,
        thread_id: str,
        recipient: str,
        reply_text: str,
        confirm: bool = False,
    ) -> dict:
        req = SendApprovedReplyRequest(
            approval_id=approval_id,
            message_id=message_id,
            thread_id=thread_id,
            recipient=recipient,
            reply_text=reply_text,
            confirm=confirm,
        )
        if not req.confirm:
            return SendApprovedReplyResponse(
                status="rejected_invalid_approval",
                approval_id=req.approval_id,
                message_id=req.message_id,
                thread_id=req.thread_id,
                recipient=req.recipient,
                note="Explicit confirm=True is required to send.",
            ).model_dump()

        record = self._approvals.get(req.approval_id)
        expected_hash = compute_binding_hash(
            req.message_id,
            req.thread_id,
            req.recipient,
            req.reply_text,
            req.approval_id,
        )
        if (
            record is None
            or record["status"] != "pending"
            or record["binding_hash"] != expected_hash
        ):
            return SendApprovedReplyResponse(
                status="rejected_invalid_approval",
                approval_id=req.approval_id,
                message_id=req.message_id,
                thread_id=req.thread_id,
                recipient=req.recipient,
                note="Approval is missing, voided (e.g. after edit), already used, or mismatched.",
            ).model_dump()

        # Never retry an uncertain/timed-out attempt blindly.
        if req.approval_id in self._uncertain_attempts:
            return SendApprovedReplyResponse(
                status="unknown_timeout",
                approval_id=req.approval_id,
                message_id=req.message_id,
                thread_id=req.thread_id,
                recipient=req.recipient,
                note="Previous send outcome is unknown; verify Sent mail before taking action.",
            ).model_dump()

        # Duplicate-send checks: local ledger + Sent folder / thread check
        # (excluding the original source message_id so self-sent test threads work).
        ledger_key = (req.message_id, req.reply_text)
        existing_sent = self._provider.check_sent_for_reply(
            req.thread_id,
            req.recipient,
            exclude_message_id=req.message_id,
        )
        if ledger_key in self._send_ledger or existing_sent:
            return SendApprovedReplyResponse(
                status="blocked_duplicate",
                approval_id=req.approval_id,
                message_id=req.message_id,
                thread_id=req.thread_id,
                recipient=req.recipient,
                verified_in_sent=bool(existing_sent),
                note="Duplicate send prevented: reply already recorded or found in Sent mail.",
            ).model_dump()

        try:
            sent_id = self._provider.send_reply(
                message_id=req.message_id,
                thread_id=req.thread_id,
                recipient=req.recipient,
                subject=record["subject"],
                body_text=req.reply_text,
            )
            record["status"] = "sent"
            self._send_ledger.add(ledger_key)
            verified_ids = self._provider.check_sent_for_reply(
                req.thread_id,
                req.recipient,
                exclude_message_id=req.message_id,
            )
            return SendApprovedReplyResponse(
                status="sent",
                approval_id=req.approval_id,
                message_id=req.message_id,
                thread_id=req.thread_id,
                recipient=req.recipient,
                sent_message_id=sent_id,
                verified_in_sent=sent_id in verified_ids,
                note="Reply sent and recorded.",
            ).model_dump()
        except ProviderTimeoutError:
            record["status"] = "unknown"
            self._uncertain_attempts.add(req.approval_id)
            return SendApprovedReplyResponse(
                status="unknown_timeout",
                approval_id=req.approval_id,
                message_id=req.message_id,
                thread_id=req.thread_id,
                recipient=req.recipient,
                verified_in_sent=False,
                note="Send timed out; outcome is unknown. Do not retry without checking Sent mail.",
            ).model_dump()
        except (ValueError, ProviderConfigurationError) as exc:
            raise ValueError(sanitize_error_message(str(exc))) from exc

    def verify_sent(
        self,
        thread_id: str,
        recipient: str,
        exclude_message_id: str | None = None,
    ) -> dict:
        req = VerifySentRequest(
            thread_id=thread_id,
            recipient=recipient,
            exclude_message_id=exclude_message_id,
        )
        sent_ids = self._provider.check_sent_for_reply(
            req.thread_id,
            req.recipient,
            exclude_message_id=req.exclude_message_id,
        )
        return VerifySentResponse(
            thread_id=req.thread_id,
            recipient=req.recipient,
            found_in_sent=bool(sent_ids),
            sent_message_ids=sent_ids,
        ).model_dump()


# Backward-compatible alias for Stage 1 imports
MetadataService = EmailWorkflowService
