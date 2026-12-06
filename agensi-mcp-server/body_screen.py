"""Deterministic local email-body screening engine (Stage 2).

Executes entirely inside the local Python process:
  - Zero network calls.
  - Zero LLM calls.
  - Never logs raw body content.
  - Never includes raw body text or sensitive values in error/reason strings.
  - Fails closed (BLOCK or REVIEW) on empty, malformed, unsupported-encoding,
    or ambiguous content.

Outcomes:
  - BLOCK:  Sensitive content detected. `safe_body` is ALWAYS None.
  - REVIEW: Uncertain, empty, malformed, or ambiguous content. `safe_body` is ALWAYS None.
  - ALLOW:  No sensitive indicator matched by these deterministic rules.
            ALLOW does NOT guarantee the content is universally safe.
"""

import base64
import binascii
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
import quopri
import re
from typing import Literal


BodyDecision = Literal["BLOCK", "REVIEW", "ALLOW"]

_SUPPORTED_TRANSFER_ENCODINGS = frozenset({"", "7bit", "8bit", "base64", "quoted-printable"})
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_HTML_HINT_RE = re.compile(r"<(?:html|body|div|p|span|table|tr|td|br|a|script|style)\b", re.IGNORECASE)


@dataclass(frozen=True)
class BodyScreenResult:
    """Explainable deterministic body screening result."""

    decision: BodyDecision
    category: str
    reason: str
    safe_body: str | None
    note: str = (
        "ALLOW means only that no configured deterministic rule matched; "
        "it does not certify universal safety."
    )


class _TextExtractor(HTMLParser):
    """Minimal stdlib HTML-to-text extractor skipping script/style blocks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        lower = tag.lower()
        if lower in ("script", "style"):
            self._skip_depth += 1
        elif lower in ("br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4"):
            self._chunks.append(" ")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1
        elif lower in ("p", "div", "li", "tr", "h1", "h2", "h3", "h4"):
            self._chunks.append(" ")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(data)

    def handle_entityref(self, name: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(unescape(f"&#{name};"))

    def get_text(self) -> str:
        return "".join(self._chunks)


# ---------------------------------------------------------------------------
# Ordered deterministic rule groups (first match wins)
#
# Each entry: (compiled_regex, decision, category, reason)
# ---------------------------------------------------------------------------

_BLOCK_RULES_RAW: list[tuple[str, str, str]] = [
    # 1. OTP and authentication codes
    (
        r"(?:"
        r"\b(?:otp|one[ -]?time[ -]?(?:password|passcode|pin|code)|verification code"
        r"|authentication code|authenticator code|sign.?in code|login code"
        r"|access code|security code|2fa|mfa|two[ -]?factor|2[ -]?step verification|two[ -]?step)\b"
        r"|\b(?:your|the).{0,20}\b(?:otp|pin|code)\b.{0,10}(?:is|:)\s*[a-z0-9]{4,10}\b"
        r"|\b\d{4,8}\s+is\s+your\b.{0,20}\b(?:code|otp|pin)\b"
        r"|\benter\b.{0,15}\b(?:otp|pin|verification code|security code)\b"
        r"|\bdo not share\b.{0,30}\b(?:otp|code|pin|password)\b"
        r")",
        "authentication_code",
        "Authentication code or OTP indicator detected in body.",
    ),
    # 2. Security alerts and suspicious login notifications
    (
        r"\b("
        r"security alert|security notice|security warning"
        r"|suspicious (?:sign.?in|login|activity|access)"
        r"|new (?:login|sign.?in|device|location).{0,25}(?:detected|noticed|added|authorized)"
        r"|(?:signed in|logged in|sign.?in|login).{0,25}(?:new device|new location|unrecognized|unusual)"
        r"|unusual (?:activity|access|login|sign.?in)"
        r"|unauthorized (?:access|login|sign.?in|activity)"
        r"|account (?:locked|suspended|compromised|disabled|blocked)"
        r"|failed (?:login|sign.?in)|multiple (?:failed|unsuccessful) (?:login|sign.?in)"
        r"|unrecognized (?:device|location|login|sign.?in)"
        r"|fraud (?:alert|detected|warning|notice)"
        r"|if you did not (?:sign|log|login|request|authorize)"
        r"|if this wasn['’]?t you"
        r")\b",
        "security_alert",
        "Security alert or suspicious login indicator detected in body.",
    ),
    # 3. Payment, card, and transaction information
    (
        r"(?:"
        r"\b(?:credit|debit)[ -]?card\b.{0,30}\b(?:used|charged|transaction|alert|ending|last 4|statement)\b"
        r"|\bcard (?:ending in|last 4(?: digits)?)\s*\*?\d{4}\b"
        r"|\b(?:cvv|cvc)\b"
        r"|\b(?:debited|credited|withdrawn|deposited)\b.{0,30}(?:rs\.?|inr|₹|\$|usd|eur)\s*[\d,]+"
        r"|\b(?:rs\.?|inr|₹|\$|usd|eur)\s*[\d,]+.{0,30}\b(?:debited|credited|withdrawn|deposited)\b"
        r"|\btransaction (?:alert|notification|receipt|detail|statement|history|successful|failed|id)\b"
        r"|\bpayment (?:receipt|confirmation|failed|declined|overdue|reminder|processed|successful)\b"
        r"|\bpayment due\b"
        r"|\brefund (?:processed|issued|initiated|status)\b"
        r"|\bwire transfer\b"
        r"|\b(?:neft|rtgs|imps|upi).{0,25}(?:transfer|payment|receipt|confirm|fail|success|ref)\b"
        r"|\b(?:transfer|payment).{0,25}(?:neft|rtgs|imps|upi)\b"
        r")",
        "payment_card_transaction",
        "Payment, card, or transaction indicator detected in body.",
    ),
    # 4. Banking and financial statements
    (
        r"\b("
        r"(?:my)?bank|banking"
        r"|bank (?:statement|transfer|mandate|details|account)"
        r"|account (?:statement|balance)"
        r"|statement of account|financial statement"
        r"|salary|payslip|pay slip|pay stub"
        r"|invoice|amount due"
        r"|emi|loan (?:statement|due|overdue|payment|reminder|disburse)"
        r"|auto.?debit|standing order|direct debit"
        r"|(?:iban|swift|ifsc|routing)\s*(?:code|number)?"
        r")\b",
        "banking_financial",
        "Banking or financial statement indicator detected in body.",
    ),
    # 5. Password resets and account recovery
    (
        r"(?:"
        r"\b(?:password|passcode|passphrase)\b.{0,30}\b(?:reset|recover|recovery|change|temporary|update)\b"
        r"|\b(?:reset|recover|change|update)\b.{0,30}\b(?:password|passcode|passphrase)\b"
        r"|\b(?:password|passcode|passphrase)\s+\S*expir"
        r"|\bpassword\b.{0,15}\bexpir"
        r"|\bforgot(?:ten)?\b.{0,10}\bpassword\b"
        r"|\bcreate\b.{0,15}\bnew\b.{0,10}\bpassword\b"
        r"|\bconfirm\b.{0,10}\b(?:your\s+)?(?:email|account)\b"
        r"|\bverify\b.{0,10}\b(?:your\s+)?(?:email|account|identity)\b"
        r"|\b(?:activate|reactivate|unlock)\b.{0,10}\b(?:your\s+)?account\b"
        r"|\baccount\b.{0,40}\b(?:unlock|activation|verification)\b"
        r")",
        "password_recovery",
        "Password reset or account recovery indicator detected in body.",
    ),
    # 6. KYC and identity documents
    (
        r"\b("
        r"kyc|know your customer|aadhaar|aadhar"
        r"|passport (?:verification|number|update|expir|renewal|required)"
        r"|identity verification|id verification|id proof"
        r"|tax return|tax (?:documents?|form|filing|statement)"
        r"|pan card|pan number"
        r"|driving licen[cs]e|driver.{0,4}licen[cs]e"
        r"|national id|national identity"
        r"|social security (?:number|card|ssn)|\bssn\b"
        r"|birth certificate|voter id|voter.{0,6}card"
        r")\b",
        "kyc_identity",
        "KYC or identity document indicator detected in body.",
    ),
    # 7. Legal or confidential communications
    (
        r"\b("
        r"legal notice|legal action|legal (?:warning|demand|letter)"
        r"|court order|court (?:summons|notice|filing)"
        r"|summons|subpoena|cease and desist|demand letter"
        r"|notice of (?:claim|default|termination)"
        r"|arbitration (?:notice|demand|proceeding)"
        r"|confidential(?: and proprietary)?|strictly confidential"
        r"|privileged (?:and confidential|communication|document)"
        r"|attorney.?client|without prejudice"
        r"|\bnda\b|non.?disclosure"
        r")\b",
        "legal_confidential",
        "Legal or confidential communication indicator detected in body.",
    ),
    # 8. Personal information and sensitive identifiers
    (
        r"(?:"
        r"\b\d{3}-\d{2}-\d{4}\b"  # SSN format
        r"|\b(?:bank account|account)\s*(?:no\.?|number|#)\s*[:\-]?\s*\d{6,}\b"
        r"|\b(?:taxpayer|tin|ein|passport)\s*(?:no\.?|number|id)\s*[:\-]?\s*[a-z0-9]{5,}\b"
        r"|\b(?:medical record|patient id|diagnosis|prescription|health insurance|insurance policy|claim number)\b"
        r")",
        "personal_sensitive_id",
        "Sensitive personal identifier or protected record indicator detected in body.",
    ),
]

_REVIEW_RULES_RAW: list[tuple[str, str, str]] = [
    # 9. Ambiguous or uncertain content (fail closed to REVIEW)
    (
        r"(?:"
        r"\[(?:message clipped|truncated|content omitted)\]"
        r"|\bencrypted (?:attachment|file|message|pdf)\b"
        r"|\bpassword[- ]protected (?:attachment|file|pdf|zip)\b"
        r"|\bview this email in your browser to see (?:the )?(?:full|complete) message\b"
        r")",
        "ambiguous_or_uncertain",
        "Truncated, encrypted, or incomplete body content requires manual review.",
    ),
]

_COMPILED_BLOCK_RULES = tuple(
    (re.compile(pattern, re.IGNORECASE), category, reason)
    for pattern, category, reason in _BLOCK_RULES_RAW
)
_COMPILED_REVIEW_RULES = tuple(
    (re.compile(pattern, re.IGNORECASE), category, reason)
    for pattern, category, reason in _REVIEW_RULES_RAW
)


def _decode_raw_body(
    raw_body: object,
    charset: str | None,
    transfer_encoding: str | None,
) -> tuple[str | None, str | None]:
    """Decode bytes / transfer encodings strictly; return (text, error_reason)."""
    if raw_body is None:
        return None, "Body content is missing."

    if isinstance(raw_body, bytes):
        enc = (charset or "utf-8").strip() or "utf-8"
        try:
            text = raw_body.decode(enc, errors="strict")
        except (LookupError, UnicodeDecodeError):
            return None, "Body encoding is unsupported or failed strict decoding."
    elif isinstance(raw_body, str):
        text = raw_body
    else:
        return None, "Body content type is invalid."

    t_enc = (transfer_encoding or "").strip().lower()
    if t_enc not in _SUPPORTED_TRANSFER_ENCODINGS:
        return None, "Transfer encoding is unsupported."

    if t_enc == "base64":
        try:
            decoded_bytes = base64.b64decode(text.encode("ascii"), validate=True)
            text = decoded_bytes.decode(charset or "utf-8", errors="strict")
        except (binascii.Error, UnicodeEncodeError, UnicodeDecodeError, LookupError):
            return None, "Base64 body payload failed strict decoding."
    elif t_enc == "quoted-printable":
        try:
            decoded_bytes = quopri.decodestring(text.encode("ascii", errors="strict"))
            text = decoded_bytes.decode(charset or "utf-8", errors="strict")
        except (UnicodeEncodeError, UnicodeDecodeError, LookupError):
            return None, "Quoted-printable body payload failed strict decoding."

    return text, None


def _normalize_content(text: str, content_type: str) -> tuple[str | None, str | None]:
    """Extract readable plain text from HTML or plain text; fail closed on errors."""
    is_html = "html" in (content_type or "").lower() or bool(_HTML_HINT_RE.search(text))
    if is_html:
        try:
            parser = _TextExtractor()
            parser.feed(text)
            parser.close()
            extracted = parser.get_text()
        except Exception:
            return None, "HTML body parsing failed."
    else:
        extracted = unescape(text)

    if _ZERO_WIDTH_RE.search(extracted):
        return None, "Body contains zero-width obfuscation characters."

    if "\ufffd" in extracted:
        return None, "Body contains replacement characters from malformed text."

    normalized = re.sub(r"\s+", " ", extracted).strip()
    if not normalized or len(normalized) < 3:
        return None, "Body content is empty or too short to evaluate safely."

    return normalized, None


def screen_body(
    raw_body: str | bytes | None,
    *,
    content_type: str = "text/plain",
    charset: str | None = None,
    transfer_encoding: str | None = None,
) -> BodyScreenResult:
    """Deterministically screen email body text locally.

    Returns BodyScreenResult with safe_body=None for BLOCK and REVIEW.
    """
    decoded, decode_err = _decode_raw_body(raw_body, charset, transfer_encoding)
    if decode_err is not None or decoded is None:
        category = (
            "unsupported_encoding"
            if decode_err and ("encoding" in decode_err.lower() or "base64" in decode_err.lower() or "quoted-printable" in decode_err.lower())
            else "invalid_or_empty_body"
        )
        return BodyScreenResult(
            decision="REVIEW",
            category=category,
            reason=decode_err or "Body content is invalid.",
            safe_body=None,
        )

    normalized, norm_err = _normalize_content(decoded, content_type)
    if norm_err is not None or normalized is None:
        category = (
            "ambiguous_or_uncertain"
            if norm_err and ("zero-width" in norm_err.lower() or "malformed" in norm_err.lower() or "html" in norm_err.lower())
            else "invalid_or_empty_body"
        )
        return BodyScreenResult(
            decision="REVIEW",
            category=category,
            reason=norm_err or "Body content could not be normalized.",
            safe_body=None,
        )

    folded = normalized.casefold()
    for pattern, category, reason in _COMPILED_BLOCK_RULES:
        if pattern.search(folded):
            return BodyScreenResult(
                decision="BLOCK",
                category=category,
                reason=reason,
                safe_body=None,
            )

    for pattern, category, reason in _COMPILED_REVIEW_RULES:
        if pattern.search(folded):
            return BodyScreenResult(
                decision="REVIEW",
                category=category,
                reason=reason,
                safe_body=None,
            )

    return BodyScreenResult(
        decision="ALLOW",
        category="no_known_sensitive_indicator",
        reason="No configured sensitive indicator matched in body.",
        safe_body=normalized,
    )
