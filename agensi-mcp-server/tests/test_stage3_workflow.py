"""Stage 3 tests: real MCP stdio server/client integration & privacy-gated workflow."""

import asyncio
import json
from pathlib import Path
import sys

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from gmail_provider import MockGmailMetadataProvider  # noqa: E402
from mime_utils import extract_mime_body  # noqa: E402
from service import EmailWorkflowService  # noqa: E402


# ===========================================================================
# 1. Real Official MCP SDK stdio integration (no stubs)
# ===========================================================================

def test_real_fastmcp_stdio_server_and_client_roundtrip():
    """Spawn the real server.py over stdio and invoke tools via mcp.client.stdio."""
    from mcp import ClientSession, StdioServerParameters  # type: ignore
    from mcp.client.stdio import stdio_client  # type: ignore

    async def _run():
        server_params = StdioServerParameters(
            command=sys.executable,
            args=[str(_ROOT / "server.py")],
            env={"AGENSI_MCP_PROVIDER": "mock"},
        )
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                tools_resp = await session.list_tools()
                tool_names = [t.name for t in tools_resp.tools]
                assert set(tool_names) == {
                    "server_health",
                    "list_screened_metadata",
                    "read_screened_body",
                    "create_draft",
                    "prepare_reply_approval",
                    "edit_reply_approval",
                    "send_approved_reply",
                    "verify_sent",
                }
                # Confirm no unrestricted body-reading tool exists
                assert "read_email" not in tool_names
                assert "get_email_body" not in tool_names
                assert "get_thread" not in tool_names

                health_res = await session.call_tool("server_health", {})
                health = json.loads(health_res.content[0].text)
                assert health["status"] == "ok"
                assert health["transport"] == "stdio"
                assert health["auto_send_enabled"] is False
                assert health["provider"] == "mock"

                meta_res = await session.call_tool(
                    "list_screened_metadata", {"query": "is:unread", "max_results": 5}
                )
                meta = json.loads(meta_res.content[0].text)
                assert meta["count"] == 5
                for item in meta["items"]:
                    assert "body" not in item
                    assert "snippet" not in item
                    assert "payload" not in item

                # Sensitive OTP email must be blocked with safe_body=None over real MCP
                otp_res = await session.call_tool(
                    "read_screened_body", {"message_id": "mock_msg_002"}
                )
                otp = json.loads(otp_res.content[0].text)
                assert otp["decision"] == "BLOCK"
                assert otp["safe_body"] is None
                assert "482910" not in json.dumps(otp)

                # Routine email allowed only after local screening
                ok_res = await session.call_tool(
                    "read_screened_body", {"message_id": "mock_msg_001"}
                )
                ok = json.loads(ok_res.content[0].text)
                assert ok["decision"] == "ALLOW"
                assert "weekly documentation update" in ok["safe_body"]

    asyncio.run(_run())


# ===========================================================================
# 2. Privacy-gated body retrieval & MIME safety
# ===========================================================================

@pytest.mark.parametrize("msg_id,expected_cat", [
    ("mock_msg_002", "authentication_code"),
    ("mock_msg_003", "financial"),
    ("mock_msg_004", "security_alert"),
])
def test_sensitive_emails_blocked_never_return_body(msg_id, expected_cat):
    svc = EmailWorkflowService(provider=MockGmailMetadataProvider())
    res = svc.read_screened_body(msg_id)
    assert res["decision"] == "BLOCK"
    assert res["category"] == expected_cat
    assert res["safe_body"] is None


def test_malformed_mime_fails_closed_to_review():
    svc = EmailWorkflowService(provider=MockGmailMetadataProvider())
    res = svc.read_screened_body("mock_msg_005")
    assert res["decision"] == "REVIEW"
    assert res["category"] == "malformed_mime"
    assert res["safe_body"] is None


def test_attachments_are_flagged_and_never_decoded():
    payload = {
        "mimeType": "multipart/mixed",
        "parts": [
            {
                "mimeType": "text/plain",
                "body": {"data": "SGVsbG8gdGVhbQ"},
            },
            {
                "mimeType": "application/pdf",
                "filename": "secret.pdf",
                "body": {"attachmentId": "att_123"},
            },
        ],
    }
    extracted = extract_mime_body(payload)
    assert extracted.has_attachments is True
    assert extracted.raw_body == "Hello team"


# ===========================================================================
# 3. Drafts, approval binding, edit invalidation, duplicate & timeout safety
# ===========================================================================

def test_draft_creation_is_thread_bound():
    provider = MockGmailMetadataProvider()
    svc = EmailWorkflowService(provider=provider)
    draft = svc.create_draft(
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        subject="Weekly documentation update",
        reply_text="Thanks, received!",
    )
    assert draft["status"] == "draft_created"
    assert draft["thread_id"] == "mock_thr_001"
    assert len(provider.drafts) == 1


def test_edit_invalidates_prior_approval_and_prevents_old_send():
    provider = MockGmailMetadataProvider()
    svc = EmailWorkflowService(provider=provider)

    apr1 = svc.prepare_reply_approval(
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        subject="Weekly documentation update",
        reply_text="Thanks, received!",
    )
    assert apr1["status"] == "pending"
    assert apr1["sent"] is False

    # Edit invalidates apr1
    apr2 = svc.edit_reply_approval(apr1["approval_id"], "Thanks, I will review it today.")
    assert apr2["approval_id"] != apr1["approval_id"]
    assert apr2["status"] == "pending"

    # Trying to send using the old invalidated approval must fail
    rejected = svc.send_approved_reply(
        approval_id=apr1["approval_id"],
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        reply_text="Thanks, received!",
        confirm=True,
    )
    assert rejected["status"] == "rejected_invalid_approval"
    assert len(provider.sent_messages) == 0

    # Sending without confirm=True must fail
    unconfirmed = svc.send_approved_reply(
        approval_id=apr2["approval_id"],
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        reply_text="Thanks, I will review it today.",
        confirm=False,
    )
    assert unconfirmed["status"] == "rejected_invalid_approval"

    # Sending with valid apr2 and confirm=True succeeds and verifies in Sent
    sent = svc.send_approved_reply(
        approval_id=apr2["approval_id"],
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        reply_text="Thanks, I will review it today.",
        confirm=True,
    )
    assert sent["status"] == "sent"
    assert sent["verified_in_sent"] is True

    # Sent-folder verification confirms the sent message
    verify = svc.verify_sent("mock_thr_001", "colleague@example.test")
    assert verify["found_in_sent"] is True
    assert sent["sent_message_id"] in verify["sent_message_ids"]


def test_duplicate_send_prevention_blocks_second_reply():
    provider = MockGmailMetadataProvider()
    svc = EmailWorkflowService(provider=provider)

    apr1 = svc.prepare_reply_approval(
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        subject="Weekly documentation update",
        reply_text="Thanks!",
    )
    first = svc.send_approved_reply(
        approval_id=apr1["approval_id"],
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        reply_text="Thanks!",
        confirm=True,
    )
    assert first["status"] == "sent"

    apr2 = svc.prepare_reply_approval(
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        subject="Weekly documentation update",
        reply_text="Thanks again!",
    )
    dup = svc.send_approved_reply(
        approval_id=apr2["approval_id"],
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        reply_text="Thanks again!",
        confirm=True,
    )
    assert dup["status"] == "blocked_duplicate"
    assert dup["verified_in_sent"] is True
    assert len(provider.sent_messages) == 1


def test_send_timeout_records_unknown_and_blocks_blind_retry():
    provider = MockGmailMetadataProvider(simulate_timeout_on_send=True)
    svc = EmailWorkflowService(provider=provider)

    apr = svc.prepare_reply_approval(
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        subject="Weekly documentation update",
        reply_text="Thanks!",
    )
    res1 = svc.send_approved_reply(
        approval_id=apr["approval_id"],
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        reply_text="Thanks!",
        confirm=True,
    )
    assert res1["status"] == "unknown_timeout"
    assert res1["verified_in_sent"] is False

    # Retrying the timed-out approval must never blindly re-send
    res2 = svc.send_approved_reply(
        approval_id=apr["approval_id"],
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        reply_text="Thanks!",
        confirm=True,
    )
    assert res2["status"] == "rejected_invalid_approval" or res2["status"] == "unknown_timeout"
    assert len(provider.sent_messages) == 0


# ===========================================================================
# 4. Metadata-first gating before format='full' (Stage 3B Live Test 2 fix)
# ===========================================================================

def test_metadata_block_causes_zero_full_body_fetches():
    full_calls: list[str] = []

    class _SpyProvider(MockGmailMetadataProvider):
        def fetch_raw_message_for_local_screening(self, message_id: str):
            full_calls.append(message_id)
            return super().fetch_raw_message_for_local_screening(message_id)

    svc = EmailWorkflowService(provider=_SpyProvider())
    res_otp = svc.read_screened_body("mock_msg_002")
    res_bank = svc.read_screened_body("mock_msg_003")

    assert res_otp["decision"] == "BLOCK"
    assert res_otp["safe_body"] is None
    assert res_bank["decision"] == "BLOCK"
    assert res_bank["safe_body"] is None
    assert full_calls == []


def test_metadata_review_causes_zero_full_body_fetches():
    full_calls: list[str] = []
    review_fixture = {
        "message_id": "mock_msg_review",
        "thread_id": "mock_thr_review",
        "sender": "colleague@example.test",
        "subject": "",  # Missing subject -> REVIEW
        "date": "2026-11-29T10:00:00Z",
        "label_ids": ["INBOX"],
        "payload": {"mimeType": "text/plain", "body": {"data": "U0VDUkVU"}},
    }

    class _SpyProvider(MockGmailMetadataProvider):
        def fetch_raw_message_for_local_screening(self, message_id: str):
            full_calls.append(message_id)
            return super().fetch_raw_message_for_local_screening(message_id)

    svc = EmailWorkflowService(provider=_SpyProvider(fixtures=[review_fixture]))
    res = svc.read_screened_body("mock_msg_review")

    assert res["decision"] == "REVIEW"
    assert res["safe_body"] is None
    assert full_calls == []


def test_gmail_api_provider_calls_metadata_only_for_block_and_full_only_for_allow(monkeypatch):
    import base64
    from gmail_provider import GmailApiMetadataProvider

    formats_requested: list[str] = []

    class _FakeExec:
        def __init__(self, data):
            self._data = data

        def execute(self):
            return self._data

    class _FakeMessages:
        def get(self, userId, id, format, metadataHeaders=None):
            formats_requested.append(f"{id}:{format}")
            if id == "id_block":
                return _FakeExec({
                    "id": "id_block",
                    "threadId": "thr_block",
                    "labelIds": ["INBOX"],
                    "payload": {
                        "headers": [
                            {"name": "From", "value": "noreply@auth.example.test"},
                            {"name": "Subject", "value": "Your OTP code"},
                            {"name": "Date", "value": "2026-11-29"},
                        ]
                    },
                })
            if format == "metadata":
                return _FakeExec({
                    "id": "id_allow",
                    "threadId": "thr_allow",
                    "labelIds": ["INBOX"],
                    "payload": {
                        "headers": [
                            {"name": "From", "value": "colleague@example.test"},
                            {"name": "Subject", "value": "Weekly update"},
                            {"name": "Date", "value": "2026-11-29"},
                        ]
                    },
                })
            encoded = base64.urlsafe_b64encode(b"Routine update text.").decode("ascii")
            return _FakeExec({
                "id": "id_allow",
                "threadId": "thr_allow",
                "labelIds": ["INBOX"],
                "payload": {
                    "mimeType": "text/plain",
                    "headers": [
                        {"name": "From", "value": "colleague@example.test"},
                        {"name": "Subject", "value": "Weekly update"},
                        {"name": "Date", "value": "2026-11-29"},
                    ],
                    "body": {"data": encoded},
                },
            })

    fake_service = type(
        "_FakeSvc",
        (),
        {"users": lambda self: type("_U", (), {"messages": lambda self: _FakeMessages()})()},
    )()

    provider = GmailApiMetadataProvider(credentials_path="c.json", token_path="t.json")
    monkeypatch.setattr(provider, "_build_service", lambda: fake_service)

    svc = EmailWorkflowService(provider=provider)
    res_block = svc.read_screened_body("id_block")
    assert res_block["decision"] == "BLOCK"
    assert res_block["safe_body"] is None
    assert formats_requested == ["id_block:metadata"]

    res_allow = svc.read_screened_body("id_allow")
    assert res_allow["decision"] == "ALLOW"
    assert res_allow["safe_body"] == "Routine update text."
    assert formats_requested == ["id_block:metadata", "id_allow:metadata", "id_allow:full"]
