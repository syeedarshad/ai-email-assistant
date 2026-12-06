"""Gmail provider abstraction, mock provider, and Gmail REST API provider (Stage 3)."""

from abc import ABC, abstractmethod
import base64
from email.message import EmailMessage
from email.utils import parseaddr
import os
from pathlib import Path
from typing import Any

from models import PROHIBITED_METADATA_FIELDS


METADATA_HEADERS = ("From", "Subject", "Date")

# Minimal OAuth scopes for Stage 3 (metadata/body read + drafts + send).
GMAIL_SCOPES = (
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
)


class ProviderConfigurationError(RuntimeError):
    """Raised when live Gmail authentication or dependencies are unavailable."""


class ProviderTimeoutError(TimeoutError):
    """Raised when a send operation times out (uncertain outcome)."""


class ProhibitedDataError(ValueError):
    """Raised when a provider payload contains prohibited body/snippet/attachment data."""


def extract_email_address(recipient: str) -> str:
    """Extract the bare email address from plain or 'Display Name <addr>' format."""
    _, addr = parseaddr(recipient or "")
    cleaned = addr.strip()
    if not cleaned or "@" not in cleaned:
        raise ValueError("Invalid recipient email address.")
    return cleaned


def assert_metadata_only_record(record: dict[str, Any]) -> dict[str, Any]:
    """Validate that a raw metadata record contains no prohibited body/snippet fields."""
    forbidden_present = PROHIBITED_METADATA_FIELDS.intersection(record.keys())
    if forbidden_present:
        raise ProhibitedDataError(
            f"Prohibited fields rejected by metadata gate: {sorted(forbidden_present)}"
        )
    return record


def _b64url_encode(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


class GmailMetadataProvider(ABC):
    """Abstract interface for privacy-gated Gmail operations."""

    provider_name: str

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if the provider is ready without exposing secrets."""

    @abstractmethod
    def list_metadata(self, query: str, max_results: int) -> list[dict[str, Any]]:
        """Return raw metadata dictionaries (never bodies, snippets, or attachments)."""

    @abstractmethod
    def fetch_message_metadata(self, message_id: str) -> dict[str, Any]:
        """Fetch metadata only for a single message (format='metadata')."""

    @abstractmethod
    def fetch_message_metadata(self, message_id: str) -> dict[str, Any]:
        service = self._build_service()
        meta = (
            service.users()
            .messages()
            .get(
                userId="me",
                id=message_id,
                format="metadata",
                metadataHeaders=list(METADATA_HEADERS),
            )
            .execute()
        )
        headers = {
            h["name"].casefold(): h["value"]
            for h in meta.get("payload", {}).get("headers", [])
            if "name" in h and "value" in h
        }
        record = {
            "message_id": meta["id"],
            "thread_id": meta.get("threadId", ""),
            "sender": headers.get("from", ""),
            "subject": headers.get("subject", ""),
            "date": headers.get("date", ""),
            "label_ids": list(meta.get("labelIds", [])),
        }
        return assert_metadata_only_record(record)

    def fetch_raw_message_for_local_screening(self, message_id: str) -> dict[str, Any]:
        """Fetch full message internally for local screening only (never exposed raw)."""

    @abstractmethod
    def create_draft(
        self,
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        body_text: str,
    ) -> str:
        """Create a thread-aware draft and return draft_id."""

    @abstractmethod
    def check_sent_for_reply(
        self,
        thread_id: str,
        recipient: str,
        exclude_message_id: str | None = None,
    ) -> list[str]:
        """Return sent message IDs in thread_id addressed to recipient, excluding source ID."""

    @abstractmethod
    def send_reply(
        self,
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        body_text: str,
    ) -> str:
        """Send a reply in thread_id and return the sent message ID."""


class MockGmailMetadataProvider(GmailMetadataProvider):
    """Deterministic offline mock provider using synthetic @example.test messages."""

    provider_name = "mock"

    _DEFAULT_MESSAGES: tuple[dict[str, Any], ...] = (
        {
            "message_id": "mock_msg_001",
            "thread_id": "mock_thr_001",
            "sender": "colleague@example.test",
            "subject": "Weekly documentation update",
            "date": "2026-11-29T09:00:00Z",
            "label_ids": ["INBOX", "UNREAD"],
            "payload": {
                "mimeType": "text/plain",
                "body": {
                    "data": _b64url_encode(
                        "Hi team, here is the weekly documentation update for Q4. No action required."
                    )
                },
            },
        },
        {
            "message_id": "mock_msg_002",
            "thread_id": "mock_thr_002",
            "sender": "noreply@auth.example.test",
            "subject": "Your OTP verification code",
            "date": "2026-11-29T09:15:00Z",
            "label_ids": ["INBOX", "UNREAD"],
            "payload": {
                "mimeType": "text/plain",
                "body": {"data": _b64url_encode("Your OTP is 482910. Do not share it.")},
            },
        },
        {
            "message_id": "mock_msg_003",
            "thread_id": "mock_thr_003",
            "sender": "alerts@examplebank.test",
            "subject": "Your monthly bank statement is ready",
            "date": "2026-11-29T09:30:00Z",
            "label_ids": ["INBOX", "UNREAD"],
            "payload": {
                "mimeType": "text/plain",
                "body": {
                    "data": _b64url_encode("Your monthly bank statement is ready for review.")
                },
            },
        },
        {
            "message_id": "mock_msg_004",
            "thread_id": "mock_thr_004",
            "sender": "security@platform.example.test",
            "subject": "Security alert: new sign-in detected",
            "date": "2026-11-29T09:45:00Z",
            "label_ids": ["INBOX", "UNREAD"],
            "payload": {
                "mimeType": "text/plain",
                "body": {
                    "data": _b64url_encode("Suspicious login detected from an unrecognized device.")
                },
            },
        },
        {
            "message_id": "mock_msg_005",
            "thread_id": "mock_thr_005",
            "sender": "partner@example.test",
            "subject": "Malformed MIME test",
            "date": "2026-11-29T10:00:00Z",
            "label_ids": ["INBOX", "UNREAD"],
            "payload": {
                "mimeType": "text/plain",
                "body": {"data": "%%%NOT_VALID_BASE64%%%"},
            },
        },
    )

    def __init__(
        self,
        fixtures: list[dict[str, Any]] | None = None,
        simulate_timeout_on_send: bool = False,
        sent_messages: list[dict[str, Any]] | None = None,
    ) -> None:
        self._messages: list[dict[str, Any]] = (
            list(fixtures) if fixtures is not None else [dict(m) for m in self._DEFAULT_MESSAGES]
        )
        self.drafts: list[dict[str, Any]] = []
        self.sent_messages: list[dict[str, Any]] = list(sent_messages) if sent_messages else []
        self.simulate_timeout_on_send = simulate_timeout_on_send

    def is_configured(self) -> bool:
        return True

    def list_metadata(self, query: str, max_results: int) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for raw in self._messages[:max_results]:
            meta = {k: v for k, v in raw.items() if k != "payload"}
            assert_metadata_only_record(meta)
            results.append(meta)
        return results

    def fetch_message_metadata(self, message_id: str) -> dict[str, Any]:
        for raw in self._messages:
            if raw.get("message_id") == message_id:
                meta = {k: v for k, v in raw.items() if k != "payload"}
                return assert_metadata_only_record(meta)
        raise ValueError(f"Message not found: {message_id}")

    def fetch_raw_message_for_local_screening(self, message_id: str) -> dict[str, Any]:
        for raw in self._messages:
            if raw.get("message_id") == message_id:
                return dict(raw)
        raise ValueError(f"Message not found: {message_id}")

    def create_draft(
        self,
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        body_text: str,
    ) -> str:
        draft_id = f"mock_draft_{len(self.drafts) + 1:03d}"
        self.drafts.append(
            {
                "draft_id": draft_id,
                "message_id": message_id,
                "thread_id": thread_id,
                "recipient": recipient,
                "subject": subject,
                "body_text": body_text,
            }
        )
        return draft_id

    def check_sent_for_reply(
        self,
        thread_id: str,
        recipient: str,
        exclude_message_id: str | None = None,
    ) -> list[str]:
        target_addr = extract_email_address(recipient).casefold()
        matches: list[str] = []
        for m in self.sent_messages:
            sent_id = m["sent_message_id"]
            if exclude_message_id and sent_id == exclude_message_id:
                continue
            msg_addr = extract_email_address(m["recipient"]).casefold()
            if m["thread_id"] == thread_id and msg_addr == target_addr:
                matches.append(sent_id)
        return matches

    def send_reply(
        self,
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        body_text: str,
    ) -> str:
        if self.simulate_timeout_on_send:
            raise ProviderTimeoutError("Simulated send timeout; outcome unknown.")
        sent_id = f"mock_sent_{len(self.sent_messages) + 1:03d}"
        self.sent_messages.append(
            {
                "sent_message_id": sent_id,
                "in_reply_to": message_id,
                "thread_id": thread_id,
                "recipient": recipient,
                "subject": subject,
                "body_text": body_text,
            }
        )
        return sent_id


class GmailApiMetadataProvider(GmailMetadataProvider):
    """Live Gmail API provider using format='metadata' for listing and local-only body screening."""

    provider_name = "gmail_api"

    def __init__(
        self,
        credentials_path: str | None = None,
        token_path: str | None = None,
    ) -> None:
        self._credentials_path = credentials_path or os.getenv("GMAIL_CREDENTIALS_PATH", "")
        self._token_path = token_path or os.getenv("GMAIL_TOKEN_PATH", "")

    def is_configured(self) -> bool:
        return bool(
            self._credentials_path
            and self._token_path
            and os.path.exists(self._token_path)
        )

    @staticmethod
    def _persist_token(token_path: str, token_json: str) -> None:
        Path(token_path).write_text(token_json, encoding="utf-8")

    def _load_or_refresh_credentials(self):
        if not self.is_configured():
            raise ProviderConfigurationError(
                "Live Gmail OAuth credentials are not configured. Use mock mode or complete OAuth setup."
            )
        try:
            from google.auth.transport.requests import Request  # type: ignore
            from google.oauth2.credentials import Credentials  # type: ignore
        except ImportError as exc:
            raise ProviderConfigurationError(
                "Google API client dependencies are not installed."
            ) from exc

        creds = Credentials.from_authorized_user_file(
            self._token_path,
            scopes=list(GMAIL_SCOPES),
        )
        if not creds.valid:
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
                self._persist_token(self._token_path, creds.to_json())
            else:
                raise ProviderConfigurationError(
                    "OAuth token is invalid or missing a refresh token. Re-run auth_bootstrap.py."
                )
        return creds

    def _build_service(self):
        try:
            from googleapiclient.discovery import build  # type: ignore
        except ImportError as exc:
            raise ProviderConfigurationError(
                "Google API client dependencies are not installed."
            ) from exc

        creds = self._load_or_refresh_credentials()
        return build("gmail", "v1", credentials=creds, cache_discovery=False)

    def list_metadata(self, query: str, max_results: int) -> list[dict[str, Any]]:
        service = self._build_service()
        listed = (
            service.users()
            .messages()
            .list(userId="me", q=query, maxResults=max_results)
            .execute()
        )
        items: list[dict[str, Any]] = []
        for msg_ref in listed.get("messages", []):
            meta = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=msg_ref["id"],
                    format="metadata",
                    metadataHeaders=list(METADATA_HEADERS),
                )
                .execute()
            )
            headers = {
                h["name"].casefold(): h["value"]
                for h in meta.get("payload", {}).get("headers", [])
                if "name" in h and "value" in h
            }
            record = {
                "message_id": meta["id"],
                "thread_id": meta.get("threadId", ""),
                "sender": headers.get("from", ""),
                "subject": headers.get("subject", ""),
                "date": headers.get("date", ""),
                "label_ids": list(meta.get("labelIds", [])),
            }
            assert_metadata_only_record(record)
            items.append(record)
        return items

    def fetch_message_metadata(self, message_id: str) -> dict[str, Any]:
        service = self._build_service()
        meta = (
            service.users()
            .messages()
            .get(
                userId="me",
                id=message_id,
                format="metadata",
                metadataHeaders=list(METADATA_HEADERS),
            )
            .execute()
        )
        headers = {
            h["name"].casefold(): h["value"]
            for h in meta.get("payload", {}).get("headers", [])
            if "name" in h and "value" in h
        }
        record = {
            "message_id": meta["id"],
            "thread_id": meta.get("threadId", ""),
            "sender": headers.get("from", ""),
            "subject": headers.get("subject", ""),
            "date": headers.get("date", ""),
            "label_ids": list(meta.get("labelIds", [])),
        }
        return assert_metadata_only_record(record)

    def fetch_raw_message_for_local_screening(self, message_id: str) -> dict[str, Any]:
        service = self._build_service()
        full = (
            service.users()
            .messages()
            .get(userId="me", id=message_id, format="full")
            .execute()
        )
        payload = full.get("payload") or {}
        headers = {
            h["name"].casefold(): h["value"]
            for h in payload.get("headers", [])
            if "name" in h and "value" in h
        }
        return {
            "message_id": full["id"],
            "thread_id": full.get("threadId", ""),
            "sender": headers.get("from", ""),
            "subject": headers.get("subject", ""),
            "date": headers.get("date", ""),
            "label_ids": list(full.get("labelIds", [])),
            "payload": payload,
        }

    def create_draft(
        self,
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        body_text: str,
    ) -> str:
        service = self._build_service()
        msg = EmailMessage()
        msg["To"] = extract_email_address(recipient)
        msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
        msg["In-Reply-To"] = message_id
        msg["References"] = message_id
        msg.set_content(body_text)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
        created = (
            service.users()
            .drafts()
            .create(userId="me", body={"message": {"raw": raw, "threadId": thread_id}})
            .execute()
        )
        return created["id"]

    def check_sent_for_reply(
        self,
        thread_id: str,
        recipient: str,
        exclude_message_id: str | None = None,
    ) -> list[str]:
        service = self._build_service()
        bare_addr = extract_email_address(recipient)
        query = f"in:sent to:{bare_addr}"
        listed = service.users().messages().list(userId="me", q=query, maxResults=20).execute()
        return [
            m["id"]
            for m in listed.get("messages", [])
            if m.get("threadId") == thread_id
            and (exclude_message_id is None or m.get("id") != exclude_message_id)
        ]

    def send_reply(
        self,
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        body_text: str,
    ) -> str:
        service = self._build_service()
        msg = EmailMessage()
        msg["To"] = extract_email_address(recipient)
        msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
        msg["In-Reply-To"] = message_id
        msg["References"] = message_id
        msg.set_content(body_text)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
        sent = (
            service.users()
            .messages()
            .send(userId="me", body={"raw": raw, "threadId": thread_id})
            .execute()
        )
        return sent["id"]
