"""Structured Pydantic schemas for the privacy-gated Gmail MCP server (Stage 3)."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


PROHIBITED_METADATA_FIELDS = frozenset({
    "snippet",
    "body",
    "body_text",
    "body_html",
    "payload",
    "raw",
    "attachments",
    "attachment_data",
    "attachment_names",
    "authentication_code",
    "otp_code",
})


class ServerHealthResponse(BaseModel):
    """Non-sensitive server health status."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    server_name: str = "ai-email-assistant-privacy-mcp"
    version: str = "0.2.0-stage3"
    transport: Literal["stdio"] = "stdio"
    mode: Literal["privacy_gated"] = "privacy_gated"
    auto_send_enabled: bool = False
    provider: Literal["mock", "gmail_api"]
    gmail_configured: bool
    exposed_tools: list[str]


class ListScreenedMetadataRequest(BaseModel):
    """Validated input parameters for list_screened_metadata."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(default="is:unread", max_length=256)
    max_results: int = Field(default=10, ge=1, le=25)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("query must not be empty")
        return cleaned


class ScreenedMetadataItem(BaseModel):
    """Strict metadata-only email item."""

    model_config = ConfigDict(extra="forbid")

    message_id: str = Field(min_length=1)
    thread_id: str = Field(min_length=1)
    sender: str
    subject: str
    date: str
    label_ids: list[str] = Field(default_factory=list)
    screening_decision: Literal["BLOCK", "REVIEW", "ALLOW_METADATA"]
    screening_reason: str


class ListScreenedMetadataResponse(BaseModel):
    """Structured response from list_screened_metadata."""

    model_config = ConfigDict(extra="forbid")

    provider: Literal["mock", "gmail_api"]
    count: int = Field(ge=0)
    items: list[ScreenedMetadataItem]
    note: str = (
        "Metadata-only listing. ALLOW_METADATA means no known indicator matched "
        "sender/subject metadata; it does not certify email body safety."
    )


class ReadScreenedBodyRequest(BaseModel):
    """Validated request for local-screened body retrieval."""

    model_config = ConfigDict(extra="forbid")

    message_id: str = Field(min_length=1, max_length=128)


class ReadScreenedBodyResponse(BaseModel):
    """Privacy-gated body response. safe_body is strictly None on BLOCK/REVIEW."""

    model_config = ConfigDict(extra="forbid")

    message_id: str
    thread_id: str
    decision: Literal["BLOCK", "REVIEW", "ALLOW"]
    category: str
    reason: str
    has_attachments: bool = False
    safe_body: str | None = None
    note: str = (
        "ALLOW means only that no configured deterministic rule matched; "
        "it does not certify universal safety. Attachments are never returned."
    )


class CreateDraftRequest(BaseModel):
    """Thread-aware draft creation request."""

    model_config = ConfigDict(extra="forbid")

    message_id: str = Field(min_length=1, max_length=128)
    thread_id: str = Field(min_length=1, max_length=128)
    recipient: str = Field(min_length=3, max_length=254)
    subject: str = Field(min_length=1, max_length=256)
    reply_text: str = Field(min_length=1, max_length=10000)


class CreateDraftResponse(BaseModel):
    """Result of thread-aware draft creation."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["draft_created"] = "draft_created"
    draft_id: str
    message_id: str
    thread_id: str
    recipient: str
    subject: str


class PrepareApprovalRequest(BaseModel):
    """Request to create a 5-field-bound human approval record (never sends)."""

    model_config = ConfigDict(extra="forbid")

    message_id: str = Field(min_length=1, max_length=128)
    thread_id: str = Field(min_length=1, max_length=128)
    recipient: str = Field(min_length=3, max_length=254)
    subject: str = Field(min_length=1, max_length=256)
    reply_text: str = Field(min_length=1, max_length=10000)


class ApprovalRecordResponse(BaseModel):
    """Pending approval bound to message_id, thread_id, recipient, reply_text, approval_id."""

    model_config = ConfigDict(extra="forbid")

    approval_id: str
    binding_hash: str
    status: Literal["pending", "void", "sent", "unknown"]
    message_id: str
    thread_id: str
    recipient: str
    subject: str
    reply_text: str
    sent: bool = False
    notice: str = "This message has not been sent. Explicit approval is required."


class EditApprovalRequest(BaseModel):
    """Edit a pending reply; voids previous approval and issues a fresh pending record."""

    model_config = ConfigDict(extra="forbid")

    approval_id: str = Field(min_length=1, max_length=128)
    new_reply_text: str = Field(min_length=1, max_length=10000)


class SendApprovedReplyRequest(BaseModel):
    """Explicit send request bound to an active approval_id and exact reply text."""

    model_config = ConfigDict(extra="forbid")

    approval_id: str = Field(min_length=1, max_length=128)
    message_id: str = Field(min_length=1, max_length=128)
    thread_id: str = Field(min_length=1, max_length=128)
    recipient: str = Field(min_length=3, max_length=254)
    reply_text: str = Field(min_length=1, max_length=10000)
    confirm: bool = False


class SendApprovedReplyResponse(BaseModel):
    """Explicit send outcome; never claims success without confirmation."""

    model_config = ConfigDict(extra="forbid")

    status: Literal[
        "sent",
        "blocked_duplicate",
        "rejected_invalid_approval",
        "unknown_timeout",
    ]
    approval_id: str
    message_id: str
    thread_id: str
    recipient: str
    sent_message_id: str | None = None
    verified_in_sent: bool = False
    note: str


class VerifySentRequest(BaseModel):
    """Request to verify whether a reply exists in Sent mail / thread."""

    model_config = ConfigDict(extra="forbid")

    thread_id: str = Field(min_length=1, max_length=128)
    recipient: str = Field(min_length=3, max_length=254)
    exclude_message_id: str | None = Field(default=None, max_length=128)


class VerifySentResponse(BaseModel):
    """Sent-folder verification outcome."""

    model_config = ConfigDict(extra="forbid")

    thread_id: str
    recipient: str
    found_in_sent: bool
    sent_message_ids: list[str] = Field(default_factory=list)
