# Local Privacy-Gated Gmail MCP Server (Stage 1 Prototype)

Isolated companion `stdio` MCP server for the Agensi AI Email Assistant.
**Stage 1 status:** Metadata-only prototype with an offline mock provider. Live Gmail integration is **not** tested or enabled by default.

---

## Exposed Tools (Stage 1)

| Tool | Purpose |
|---|---|
| `server_health` | Returns server status, version, transport, provider mode, and exposed tool names (no secrets). |
| `list_screened_metadata` | Returns only `message_id`, `thread_id`, `sender`, `subject`, `date`, `label_ids`, plus local `screening_decision` and `screening_reason`. |

**Intentionally omitted:** `read_email`, `get_email_body`, `get_thread`, and any unrestricted Gmail search or send tools.

---

## Windows Setup (Local Development)

1. Create and activate a virtual environment inside `agensi-mcp-server\`:
   ```powershell
   cd D:\ai-email-assistant\agensi-mcp-server
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Run automated offline tests:
   ```powershell
   python -m pytest .\tests -q -v
   ```
3. Run the `stdio` server manually (mock mode by default):
   ```powershell
   python .\server.py
   ```

---

## Example Antigravity `mcp_config.json` Snippet

> Do **not** add this until you have installed the dependencies above. Keep your existing `agensi` entry unchanged.

```json
{
  "mcpServers": {
    "ai-email-privacy": {
      "command": "D:\\ai-email-assistant\\agensi-mcp-server\\.venv\\Scripts\\python.exe",
      "args": ["D:\\ai-email-assistant\\agensi-mcp-server\\server.py"],
      "env": {
        "AGENSI_MCP_PROVIDER": "mock"
      }
    }
  }
}
```

---

## Remaining Requirements for Live Gmail Integration

1. Install dependencies in a dedicated `.venv` (`mcp`, `google-api-python-client`, `google-auth-oauthlib`).
2. Obtain Google Cloud OAuth desktop credentials for a **disposable test Gmail account** (never commit `credentials.json` or `token.json`).
3. Set `AGENSI_MCP_PROVIDER=gmail_api`, `GMAIL_CREDENTIALS_PATH`, and `GMAIL_TOKEN_PATH` in a local `.env` (gitignored).
4. Implement and test Stage 2 deterministic body screening before adding any `read_screened_body` tool.
