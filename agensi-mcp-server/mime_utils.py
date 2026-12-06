"""Safe MIME payload decoder for local pre-screening only.

Never executes scripts, never extracts attachment bytes, and decodes strictly
so malformed base64 or unsupported charsets fail closed.
"""

import base64
import binascii
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ExtractedMimeBody:
    """Result of local MIME extraction before body screening."""

    raw_body: str | None
    content_type: str
    has_attachments: bool
    decode_error: str | None = None


def _decode_b64url_strict(data: str) -> bytes:
    """Decode Gmail API base64url body data strictly."""
    if not isinstance(data, str) or not data.strip():
        raise ValueError("Empty base64url payload.")
    cleaned = data.strip()
    padding = "=" * (-len(cleaned) % 4)
    return base64.urlsafe_b64decode((cleaned + padding).encode("ascii"))


def _extract_charset(headers: list[dict[str, str]]) -> str:
    for header in headers:
        if header.get("name", "").casefold() == "content-type":
            val = header.get("value", "")
            for part in val.split(";"):
                part = part.strip()
                if part.casefold().startswith("charset="):
                    return part.split("=", 1)[1].strip().strip("\"'") or "utf-8"
    return "utf-8"


def _walk_parts(
    part: dict[str, Any],
    plain_candidates: list[tuple[str, str]],
    html_candidates: list[tuple[str, str]],
    attachments_found: list[bool],
    errors: list[str],
) -> None:
    mime_type = str(part.get("mimeType", "")).casefold()
    filename = str(part.get("filename", "")).strip()
    body = part.get("body") or {}

    if filename or body.get("attachmentId"):
        attachments_found.append(True)
        # Never decode or extract attachment content.
        return

    if mime_type in ("text/plain", "text/html"):
        data = body.get("data")
        if data is not None:
            charset = _extract_charset(part.get("headers") or [])
            try:
                raw_bytes = _decode_b64url_strict(data)
                text = raw_bytes.decode(charset, errors="strict")
                if mime_type == "text/plain":
                    plain_candidates.append((text, mime_type))
                else:
                    html_candidates.append((text, mime_type))
            except (binascii.Error, ValueError, LookupError, UnicodeError):
                errors.append("MIME body part failed strict decoding.")
        return

    for sub in part.get("parts") or []:
        if isinstance(sub, dict):
            _walk_parts(sub, plain_candidates, html_candidates, attachments_found, errors)


def extract_mime_body(payload: dict[str, Any] | None) -> ExtractedMimeBody:
    """Safely extract text/plain or text/html from a Gmail MIME payload."""
    if not isinstance(payload, dict):
        return ExtractedMimeBody(
            raw_body=None,
            content_type="text/plain",
            has_attachments=False,
            decode_error="Missing or invalid MIME payload.",
        )

    plain_candidates: list[tuple[str, str]] = []
    html_candidates: list[tuple[str, str]] = []
    attachments_found: list[bool] = []
    errors: list[str] = []

    _walk_parts(payload, plain_candidates, html_candidates, attachments_found, errors)
    has_attachments = bool(attachments_found)

    if errors:
        return ExtractedMimeBody(
            raw_body=None,
            content_type="text/plain",
            has_attachments=has_attachments,
            decode_error=errors[0],
        )

    if plain_candidates:
        return ExtractedMimeBody(
            raw_body=plain_candidates[0][0],
            content_type="text/plain",
            has_attachments=has_attachments,
        )

    if html_candidates:
        return ExtractedMimeBody(
            raw_body=html_candidates[0][0],
            content_type="text/html",
            has_attachments=has_attachments,
        )

    return ExtractedMimeBody(
        raw_body=None,
        content_type="text/plain",
        has_attachments=has_attachments,
        decode_error="No readable text/plain or text/html body part found.",
    )
