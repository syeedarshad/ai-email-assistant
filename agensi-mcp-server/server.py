"""Local stdio MCP server entrypoint using the official MCP Python SDK (Stage 3).

Exposes ONLY privacy-gated workflow tools:
  - server_health
  - list_screened_metadata
  - read_screened_body
  - create_draft
  - prepare_reply_approval
  - edit_reply_approval
  - send_approved_reply
  - verify_sent

No unrestricted body-reading tools (read_email, get_email_body, get_thread, etc.)
are registered or exposed.
"""

from pathlib import Path
import sys

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from service import EXPOSED_TOOLS, EmailWorkflowService  # noqa: E402


def build_mcp_server(service: EmailWorkflowService | None = None):
    """Build and configure the MCP stdio server instance (supports mcp 2.x and 1.x)."""
    try:
        from mcp.server.mcpserver import MCPServer  # type: ignore
    except ImportError:
        from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore

    svc = service or EmailWorkflowService.from_env()
    mcp = MCPServer("ai-email-assistant-privacy-mcp")

    @mcp.tool()
    def server_health() -> dict:
        """Return server status, version, and active mode without exposing secrets."""
        return svc.server_health()

    @mcp.tool()
    def list_screened_metadata(query: str = "is:unread", max_results: int = 10) -> dict:
        """List Gmail message metadata only (no snippets, bodies, or attachments) with local screening."""
        return svc.list_screened_metadata(query=query, max_results=max_results)

    @mcp.tool()
    def read_screened_body(message_id: str) -> dict:
        """Locally decode and screen email body before returning; never returns body on BLOCK/REVIEW."""
        return svc.read_screened_body(message_id=message_id)

    @mcp.tool()
    def create_draft(
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        reply_text: str,
    ) -> dict:
        """Create a thread-aware Gmail draft without sending."""
        return svc.create_draft(
            message_id=message_id,
            thread_id=thread_id,
            recipient=recipient,
            subject=subject,
            reply_text=reply_text,
        )

    @mcp.tool()
    def prepare_reply_approval(
        message_id: str,
        thread_id: str,
        recipient: str,
        subject: str,
        reply_text: str,
    ) -> dict:
        """Create a 5-field-bound pending approval record; never sends."""
        return svc.prepare_reply_approval(
            message_id=message_id,
            thread_id=thread_id,
            recipient=recipient,
            subject=subject,
            reply_text=reply_text,
        )

    @mcp.tool()
    def edit_reply_approval(approval_id: str, new_reply_text: str) -> dict:
        """Invalidate prior approval and create a fresh pending approval for the edited reply."""
        return svc.edit_reply_approval(approval_id=approval_id, new_reply_text=new_reply_text)

    @mcp.tool()
    def send_approved_reply(
        approval_id: str,
        message_id: str,
        thread_id: str,
        recipient: str,
        reply_text: str,
        confirm: bool = False,
    ) -> dict:
        """Send only an explicitly approved, unchanged, non-duplicate reply."""
        return svc.send_approved_reply(
            approval_id=approval_id,
            message_id=message_id,
            thread_id=thread_id,
            recipient=recipient,
            reply_text=reply_text,
            confirm=confirm,
        )

    @mcp.tool()
    def verify_sent(
        thread_id: str,
        recipient: str,
        exclude_message_id: str | None = None,
    ) -> dict:
        """Verify whether a reply exists in Sent mail for thread_id and recipient."""
        return svc.verify_sent(
            thread_id=thread_id,
            recipient=recipient,
            exclude_message_id=exclude_message_id,
        )

    assert tuple(EXPOSED_TOOLS) == (
        "server_health",
        "list_screened_metadata",
        "read_screened_body",
        "create_draft",
        "prepare_reply_approval",
        "edit_reply_approval",
        "send_approved_reply",
        "verify_sent",
    )
    return mcp


def main() -> None:
    mcp = build_mcp_server()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
