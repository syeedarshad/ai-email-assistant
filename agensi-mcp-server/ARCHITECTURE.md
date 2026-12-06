# Architecture — Stage 1 Privacy-Gated Gmail MCP Server

## Design Goal

Enforce pre-model privacy **structurally at the MCP protocol boundary** rather than relying solely on LLM prompt compliance.

```text
AI Agent (Antigravity / MCP Client)
   │  stdio (JSON-RPC)
   ▼
server.py (FastMCP — exposes ONLY server_health, list_screened_metadata)
   │
   ▼
service.py (MetadataService — Pydantic validation, secret-scrubbed errors, no content logs)
   ├──▶ privacy_gate.py (Deterministic sender/subject regex gate; zero LLM calls)
   └──▶ gmail_provider.py
           ├── MockGmailMetadataProvider (Stage 1 default)
           └── GmailApiMetadataProvider (format="metadata", metadataHeaders=["From","Subject","Date"])
```

## Privacy Boundary Rules

1. **No body-reading tools exist in Stage 1:** `read_email`, `get_email_body`, `get_thread`, and unrestricted search tools are intentionally absent.
2. **Strict schema rejection:** `ScreenedMetadataItem` uses `ConfigDict(extra="forbid")` and `assert_metadata_only_record()` explicitly rejects `snippet`, `body`, `body_text`, `body_html`, `payload`, `raw`, `attachments`, `attachment_data`, `attachment_names`, `authentication_code`, and `otp_code`.
3. **Fail-closed screening:** Missing or invalid `sender` / `subject` returns `REVIEW`; known sensitive indicators return `BLOCK`; `ALLOW_METADATA` never certifies body safety.
4. **Safe logging & errors:** `service.py` logs only counts and exception class names (never email addresses, subjects, or bodies) and scrubs token/key patterns from error messages.
