"""Regression tests for Stage 3B preflight fixes."""

import json
from pathlib import Path
import sys
import types

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import auth_bootstrap  # noqa: E402
from gmail_provider import (  # noqa: E402
    GMAIL_SCOPES,
    GmailApiMetadataProvider,
    MockGmailMetadataProvider,
    ProviderConfigurationError,
    extract_email_address,
)
from service import EmailWorkflowService  # noqa: E402


# ===========================================================================
# 1. Self-sent synthetic thread does not falsely trigger duplicate block
# ===========================================================================

def test_self_sent_source_message_in_sent_does_not_block_first_reply():
    """On a self-sent disposable test thread, the original message is in Sent."""
    self_sent_original = {
        "sent_message_id": "mock_msg_001",
        "in_reply_to": "",
        "thread_id": "mock_thr_001",
        "recipient": "colleague@example.test",
        "subject": "Weekly documentation update",
        "body_text": "Original self-sent test email.",
    }
    provider = MockGmailMetadataProvider(sent_messages=[self_sent_original])
    svc = EmailWorkflowService(provider=provider)

    # First reply to mock_msg_001 must succeed (not blocked by mock_msg_001 itself)
    apr1 = svc.prepare_reply_approval(
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        subject="Weekly documentation update",
        reply_text="First synthetic reply.",
    )
    res1 = svc.send_approved_reply(
        approval_id=apr1["approval_id"],
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        reply_text="First synthetic reply.",
        confirm=True,
    )
    assert res1["status"] == "sent"
    assert res1["verified_in_sent"] is True

    # A second reply on the same thread must still be blocked as duplicate
    apr2 = svc.prepare_reply_approval(
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        subject="Weekly documentation update",
        reply_text="Second synthetic reply.",
    )
    res2 = svc.send_approved_reply(
        approval_id=apr2["approval_id"],
        message_id="mock_msg_001",
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        reply_text="Second synthetic reply.",
        confirm=True,
    )
    assert res2["status"] == "blocked_duplicate"
    assert len(provider.sent_messages) == 2  # original + 1 reply only


# ===========================================================================
# 2. Recipient parsing (plain and display-name formats)
# ===========================================================================

@pytest.mark.parametrize("raw_recipient,expected", [
    ("colleague@example.test", "colleague@example.test"),
    ("Colleague Name <colleague@example.test>", "colleague@example.test"),
    ('"Team, Test" <team.test@example.test>', "team.test@example.test"),
])
def test_extract_email_address_handles_plain_and_display_name(raw_recipient, expected):
    assert extract_email_address(raw_recipient) == expected


@pytest.mark.parametrize("bad_recipient", ["", "not-an-email", "Display Name <>"])
def test_extract_email_address_rejects_invalid(bad_recipient):
    with pytest.raises(ValueError, match="Invalid recipient"):
        extract_email_address(bad_recipient)


def test_check_sent_for_reply_matches_display_name_and_plain_address():
    provider = MockGmailMetadataProvider(
        sent_messages=[
            {
                "sent_message_id": "mock_sent_999",
                "in_reply_to": "mock_msg_001",
                "thread_id": "mock_thr_001",
                "recipient": "Colleague <colleague@example.test>",
                "subject": "Re: Weekly documentation update",
                "body_text": "Reply",
            }
        ]
    )
    found = provider.check_sent_for_reply(
        thread_id="mock_thr_001",
        recipient="colleague@example.test",
        exclude_message_id="mock_msg_001",
    )
    assert found == ["mock_sent_999"]


# ===========================================================================
# 3. OAuth token refresh, persistence, and bootstrap (no live Google calls)
# ===========================================================================

def test_expired_token_refreshes_and_persists_without_leaking_secrets(tmp_path, monkeypatch):
    cred_file = tmp_path / "credentials.json"
    tok_file = tmp_path / "token.json"
    cred_file.write_text('{"installed":{}}', encoding="utf-8")
    tok_file.write_text('{"token":"old_tok"}', encoding="utf-8")

    refreshed_called = {"count": 0}

    class _FakeCreds:
        valid = False
        expired = True
        refresh_token = "fake_refresh_tok"

        def refresh(self, request):
            refreshed_called["count"] += 1
            self.valid = True

        def to_json(self):
            return '{"token":"new_tok","refresh_token":"fake_refresh_tok"}'

    fake_creds_mod = types.ModuleType("google.oauth2.credentials")
    fake_creds_mod.Credentials = types.SimpleNamespace(
        from_authorized_user_file=lambda path, scopes: _FakeCreds()
    )
    fake_req_mod = types.ModuleType("google.auth.transport.requests")
    fake_req_mod.Request = lambda: object()

    monkeypatch.setitem(sys.modules, "google.oauth2.credentials", fake_creds_mod)
    monkeypatch.setitem(sys.modules, "google.auth.transport.requests", fake_req_mod)

    provider = GmailApiMetadataProvider(
        credentials_path=str(cred_file),
        token_path=str(tok_file),
    )
    creds = provider._load_or_refresh_credentials()
    assert creds.valid is True
    assert refreshed_called["count"] == 1
    assert json.loads(tok_file.read_text(encoding="utf-8"))["token"] == "new_tok"


def test_invalid_token_without_refresh_token_fails_safely(tmp_path, monkeypatch):
    cred_file = tmp_path / "credentials.json"
    tok_file = tmp_path / "token.json"
    cred_file.write_text('{"installed":{}}', encoding="utf-8")
    tok_file.write_text('{"token":"bad_tok"}', encoding="utf-8")

    class _BadCreds:
        valid = False
        expired = True
        refresh_token = None

    fake_creds_mod = types.ModuleType("google.oauth2.credentials")
    fake_creds_mod.Credentials = types.SimpleNamespace(
        from_authorized_user_file=lambda path, scopes: _BadCreds()
    )
    fake_req_mod = types.ModuleType("google.auth.transport.requests")
    fake_req_mod.Request = lambda: object()

    monkeypatch.setitem(sys.modules, "google.oauth2.credentials", fake_creds_mod)
    monkeypatch.setitem(sys.modules, "google.auth.transport.requests", fake_req_mod)

    provider = GmailApiMetadataProvider(
        credentials_path=str(cred_file),
        token_path=str(tok_file),
    )
    with pytest.raises(ProviderConfigurationError, match="refresh token"):
        provider._load_or_refresh_credentials()


def test_auth_bootstrap_saves_token_with_minimal_scopes(tmp_path, monkeypatch):
    cred_file = tmp_path / "credentials.json"
    tok_file = tmp_path / "token.json"
    cred_file.write_text('{"installed":{"client_id":"cid"}}', encoding="utf-8")

    captured = {}

    class _FakeFlow:
        def run_local_server(self, port=0):
            return types.SimpleNamespace(to_json=lambda: '{"token":"bootstrapped"}')

    def _from_client_secrets_file(path, scopes):
        captured["path"] = path
        captured["scopes"] = scopes
        return _FakeFlow()

    fake_flow_mod = types.ModuleType("google_auth_oauthlib.flow")
    fake_flow_mod.InstalledAppFlow = types.SimpleNamespace(
        from_client_secrets_file=_from_client_secrets_file
    )
    monkeypatch.setitem(sys.modules, "google_auth_oauthlib.flow", fake_flow_mod)

    scopes = auth_bootstrap.run_oauth_bootstrap(str(cred_file), str(tok_file))
    assert scopes == list(GMAIL_SCOPES)
    assert captured["scopes"] == list(GMAIL_SCOPES)
    assert json.loads(tok_file.read_text(encoding="utf-8"))["token"] == "bootstrapped"


def test_auth_bootstrap_missing_credentials_fails_cleanly(tmp_path):
    with pytest.raises(FileNotFoundError, match="not found"):
        auth_bootstrap.run_oauth_bootstrap(
            str(tmp_path / "missing_credentials.json"),
            str(tmp_path / "token.json"),
        )


def test_load_local_env_reads_dotenv_and_preserves_shell_override(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment line\n"
        "\n"
        "GMAIL_CREDENTIALS_PATH=C:\\from_dotenv\\credentials.json\n"
        "GMAIL_TOKEN_PATH=C:\\from_dotenv\\token.json\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("GMAIL_CREDENTIALS_PATH", "C:\\from_shell\\credentials.json")
    monkeypatch.delenv("GMAIL_TOKEN_PATH", raising=False)

    auth_bootstrap.load_local_env(env_file)
    assert auth_bootstrap.os.environ["GMAIL_CREDENTIALS_PATH"] == "C:\\from_shell\\credentials.json"
    assert auth_bootstrap.os.environ["GMAIL_TOKEN_PATH"] == "C:\\from_dotenv\\token.json"


def test_resolve_bootstrap_paths_falls_back_to_local_files_when_env_absent(tmp_path, monkeypatch):
    monkeypatch.delenv("GMAIL_CREDENTIALS_PATH", raising=False)
    monkeypatch.delenv("GMAIL_TOKEN_PATH", raising=False)
    monkeypatch.setattr(auth_bootstrap, "_HERE", tmp_path)

    creds_path, tok_path = auth_bootstrap.resolve_bootstrap_paths([])
    assert creds_path == str(tmp_path / "credentials.json")
    assert tok_path == str(tmp_path / "token.json")


def test_resolve_bootstrap_paths_uses_dotenv_when_shell_unset(tmp_path, monkeypatch):
    monkeypatch.delenv("GMAIL_CREDENTIALS_PATH", raising=False)
    monkeypatch.delenv("GMAIL_TOKEN_PATH", raising=False)
    (tmp_path / ".env").write_text(
        "GMAIL_CREDENTIALS_PATH=D:\\custom\\creds.json\n"
        "GMAIL_TOKEN_PATH=D:\\custom\\tok.json\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(auth_bootstrap, "_HERE", tmp_path)

    creds_path, tok_path = auth_bootstrap.resolve_bootstrap_paths([])
    assert creds_path == "D:\\custom\\creds.json"
    assert tok_path == "D:\\custom\\tok.json"
