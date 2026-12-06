"""Automated offline tests for agensi-mcp-server (Stage 1: metadata-only)."""

from pathlib import Path
import sys
import types

import pytest
from pydantic import ValidationError

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from gmail_provider import (  # noqa: E402
    GmailApiMetadataProvider,
    MockGmailMetadataProvider,
    ProhibitedDataError,
)
from models import PROHIBITED_METADATA_FIELDS, ScreenedMetadataItem  # noqa: E402
import server  # noqa: E402
from service import EXPOSED_TOOLS, MetadataService, sanitize_error_message  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Server health & exposed tool boundary
# ---------------------------------------------------------------------------

def test_server_health_response_has_no_secrets():
    svc = MetadataService(provider=MockGmailMetadataProvider())
    health = svc.server_health()
    assert health["status"] == "ok"
    assert health["transport"] == "stdio"
    assert health["mode"] == "privacy_gated"
    assert health["auto_send_enabled"] is False
    assert health["provider"] == "mock"
    assert health["gmail_configured"] is True
    assert health["exposed_tools"] == list(EXPOSED_TOOLS)


def test_no_unrestricted_body_reading_tools_exposed():
    forbidden_tools = {
        "read_email",
        "get_email_body",
        "get_thread",
        "search_gmail_raw",
        "send_email",
    }
    assert forbidden_tools.isdisjoint(EXPOSED_TOOLS)


def test_build_mcp_server_registers_only_safe_tools(monkeypatch):
    """Verify FastMCP tool registration using a lightweight SDK stub if mcp is absent."""
    registered: list[str] = []

    class _StubFastMCP:
        def __init__(self, name: str) -> None:
            self.name = name

        def tool(self):
            def decorator(fn):
                registered.append(fn.__name__)
                return fn
            return decorator

    fake_mcp_pkg = types.ModuleType("mcp")
    fake_server_pkg = types.ModuleType("mcp.server")
    fake_mcpserver_mod = types.ModuleType("mcp.server.mcpserver")
    fake_mcpserver_mod.MCPServer = _StubFastMCP

    monkeypatch.setitem(sys.modules, "mcp", fake_mcp_pkg)
    monkeypatch.setitem(sys.modules, "mcp.server", fake_server_pkg)
    monkeypatch.setitem(sys.modules, "mcp.server.mcpserver", fake_mcpserver_mod)

    mcp_instance = server.build_mcp_server(MetadataService())
    assert mcp_instance.name == "ai-email-assistant-privacy-mcp"
    assert registered == list(EXPOSED_TOOLS)


# ---------------------------------------------------------------------------
# 2. Metadata schema validation & prohibited fields
# ---------------------------------------------------------------------------

def test_metadata_item_schema_accepts_only_required_fields():
    item = ScreenedMetadataItem(
        message_id="msg_1",
        thread_id="thr_1",
        sender="colleague@example.test",
        subject="Weekly update",
        date="2026-11-29T09:00:00Z",
        label_ids=["INBOX"],
        screening_decision="ALLOW_METADATA",
        screening_reason="no_known_metadata_indicator",
    )
    assert item.message_id == "msg_1"
    assert item.thread_id == "thr_1"


@pytest.mark.parametrize("prohibited_field", sorted(PROHIBITED_METADATA_FIELDS))
def test_schema_rejects_prohibited_body_or_snippet_fields(prohibited_field):
    payload = {
        "message_id": "msg_1",
        "thread_id": "thr_1",
        "sender": "colleague@example.test",
        "subject": "Weekly update",
        "date": "2026-11-29T09:00:00Z",
        "label_ids": ["INBOX"],
        "screening_decision": "ALLOW_METADATA",
        "screening_reason": "no_known_metadata_indicator",
        prohibited_field: "SHOULD_NOT_BE_ALLOWED",
    }
    with pytest.raises(ValidationError):
        ScreenedMetadataItem(**payload)


@pytest.mark.parametrize("prohibited_field", ["snippet", "body", "raw", "attachments"])
def test_service_rejects_provider_records_containing_body_or_snippet(prohibited_field):
    bad_fixture = {
        "message_id": "msg_bad",
        "thread_id": "thr_bad",
        "sender": "colleague@example.test",
        "subject": "Hello",
        "date": "2026-11-29T09:00:00Z",
        "label_ids": ["INBOX"],
        prohibited_field: "CANARY_LEAK",
    }
    svc = MetadataService(provider=MockGmailMetadataProvider(fixtures=[bad_fixture]))
    with pytest.raises(ValueError, match="Prohibited fields rejected"):
        svc.list_screened_metadata()


def test_service_rejects_raw_payload_returned_by_broken_provider():
    class _BrokenProvider(MockGmailMetadataProvider):
        def list_metadata(self, query: str, max_results: int):
            return [{
                "message_id": "msg_bad",
                "thread_id": "thr_bad",
                "sender": "colleague@example.test",
                "subject": "Hello",
                "date": "2026-11-29T09:00:00Z",
                "label_ids": ["INBOX"],
                "payload": {"body": {"data": "CANARY_LEAK"}},
            }]

    svc = MetadataService(provider=_BrokenProvider())
    with pytest.raises(ValueError, match="Prohibited fields rejected"):
        svc.list_screened_metadata()


# ---------------------------------------------------------------------------
# 3. Mock-provider behavior & privacy screening
# ---------------------------------------------------------------------------

def test_mock_provider_returns_only_metadata_and_screens_sensitive_items():
    svc = MetadataService(provider=MockGmailMetadataProvider())
    result = svc.list_screened_metadata(query="is:unread", max_results=10)

    assert result["provider"] == "mock"
    assert result["count"] == 5
    items = result["items"]
    assert len(items) == 5

    expected_keys = {
        "message_id",
        "thread_id",
        "sender",
        "subject",
        "date",
        "label_ids",
        "screening_decision",
        "screening_reason",
    }
    for item in items:
        assert set(item.keys()) == expected_keys
        assert PROHIBITED_METADATA_FIELDS.isdisjoint(item.keys())

    assert items[0]["screening_decision"] == "ALLOW_METADATA"
    assert items[1]["screening_decision"] == "BLOCK"
    assert items[1]["screening_reason"] == "authentication_code"
    assert items[2]["screening_decision"] == "BLOCK"
    assert items[2]["screening_reason"] == "financial"


def test_input_validation_rejects_empty_query_and_invalid_max_results():
    svc = MetadataService(provider=MockGmailMetadataProvider())
    with pytest.raises(ValueError):
        svc.list_screened_metadata(query="   ", max_results=5)
    with pytest.raises(ValueError):
        svc.list_screened_metadata(query="is:unread", max_results=0)
    with pytest.raises(ValueError):
        svc.list_screened_metadata(query="is:unread", max_results=100)


# ---------------------------------------------------------------------------
# 4. No secrets in returned errors & unconfigured live provider fails safely
# ---------------------------------------------------------------------------

def test_sanitize_error_message_redacts_tokens_and_keys():
    raw = "Auth failed: ya29.secret_token_123 AIzaSyFakeKey123 Bearer abc.def client_secret=xyz999"
    cleaned = sanitize_error_message(raw)
    assert "ya29.secret_token_123" not in cleaned
    assert "AIzaSyFakeKey123" not in cleaned
    assert "abc.def" not in cleaned
    assert "xyz999" not in cleaned
    assert "[REDACTED]" in cleaned


def test_unconfigured_gmail_api_provider_fails_safely_without_secrets():
    provider = GmailApiMetadataProvider(credentials_path="", token_path="")
    svc = MetadataService(provider=provider)
    health = svc.server_health()
    assert health["provider"] == "gmail_api"
    assert health["gmail_configured"] is False

    with pytest.raises(ValueError, match="not configured"):
        svc.list_screened_metadata()
