"""Deterministic metadata-only privacy screening gate.

Zero network calls, zero LLM calls. Mirrors the conservative metadata screening
semantics of agensi-skill/scripts/privacy_screen.py.
"""

import re
from typing import Literal


Decision = Literal["BLOCK", "REVIEW", "ALLOW_METADATA"]

_RULES_RAW = [
    (
        r"\b("
        r"otp"
        r"|one[ -]?time[ -]?(password|passcode|pin|code)"
        r"|verification code"
        r"|authentication code"
        r"|authenticator code"
        r"|sign.?in code"
        r"|login code"
        r"|access code"
        r"|security code"
        r"|your code is"
        r"|enter.{0,8}code"
        r"|2fa|mfa|two.factor|2.step verification|two.step"
        r")\b",
        "authentication_code",
    ),
    (
        r"\b("
        r"security alert|security notice|security warning"
        r"|suspicious (sign.?in|login|activity|access)"
        r"|new (login|sign.?in|device|location).{0,20}(detected|noticed|added|authorized)"
        r"|(login|sign.?in).{0,20}(new device|new location|unrecognized|unusual)"
        r"|unusual (activity|access|login|sign.?in)"
        r"|unauthorized (access|login|sign.?in|activity)"
        r"|account (locked|suspended|compromised|disabled|blocked)"
        r"|failed login|failed sign.?in"
        r"|multiple (failed|unsuccessful) (login|sign.?in)"
        r"|unrecognized (device|location|login|sign.?in)"
        r"|fraud (alert|detected|warning|notice)"
        r"|device not recognized|location not recognized"
        r")\b",
        "security_alert",
    ),
    (
        r"\b("
        r"kyc|know your customer|aadhaar|aadhar"
        r"|passport (verification|update|expir|renewal|required)"
        r"|identity verification|id verification|id proof"
        r"|tax return|tax (documents?|form|filing|statement)"
        r"|pan card|pan number"
        r"|driving licen[cs]e|driver.{0,4}licen[cs]e"
        r"|national id|national identity"
        r"|social security (number|card|ssn)|\bssn\b"
        r"|birth certificate|voter id|voter.{0,6}card"
        r")\b",
        "identity",
    ),
    (
        r"(?:"
        r"\b(password|passcode|passphrase)\b.{0,30}\b(reset|recover|change|temporary|update)\b"
        r"|\b(password|passcode|passphrase)\s+\S*expir"
        r"|\b(reset|recover|change|update)\b.{0,30}\b(password|passcode|passphrase)\b"
        r"|\bforgot\b.{0,10}\bpassword\b"
        r"|\bforgotten\b.{0,10}\bpassword\b"
        r"|\bcreate\b.{0,15}\bnew\b.{0,10}\bpassword\b"
        r"|\bconfirm\b.{0,10}\b(email|account)\b"
        r"|\baccount\b.{0,10}\b(verification|verified|activate|activation|reactivat)\b"
        r"|\bactivate\b.{0,10}\baccount\b"
        r"|\breactivate\b.{0,10}\baccount\b"
        r"|\bverify\b.{0,10}\b(email|account|identity)\b"
        r"|\baccount\b.{0,40}\bunlock\b"
        r"|\bunlock\b.{0,10}\baccount\b"
        r"|\bpassword\b.{0,15}\bexpir"
        r")",
        "password_account",
    ),
    (
        r"\b(my)?bank\b"
        r"|\bbanking\b"
        r"|\bcredit card\b|\bdebit card\b"
        r"|\btransaction (alert|notification|receipt|detail|statement|history)\b"
        r"|\baccount balance\b|\bpayment due\b"
        r"|\bpayment (receipt|confirmation|failed|declined|overdue|reminder|processed|successful)\b"
        r"|\bsalary\b|\bpayslip\b|\bpay slip\b|\bpay stub\b|\binvoice\b"
        r"|\bbank (statement|transfer|mandate|details)\b"
        r"|\baccount statement\b|\bwire transfer\b|\bemi\b"
        r"|\bloan (statement|due|overdue|payment|reminder|disburse)\b"
        r"|\brefund (processed|issued|initiated|status)\b"
        r"|\bauto.?debit\b|\bstanding order\b|\bdirect debit\b"
        r"|\b(neft|rtgs|imps|upi).{0,20}(transfer|payment|receipt|confirm|fail|success)\b"
        r"|\b(transfer|payment).{0,20}(neft|rtgs|imps|upi)\b"
        r"|\bstatement of account\b|\bfinancial statement\b",
        "financial",
    ),
    (
        r"\b("
        r"legal notice|legal action|legal (warning|demand|letter)"
        r"|court order|court (summons|notice|filing)"
        r"|summons|subpoena|cease and desist|demand letter"
        r"|notice of claim|notice of default|notice of termination"
        r"|arbitration (notice|demand|proceeding)"
        r"|confidential( and proprietary)?|strictly confidential"
        r"|privileged (and confidential|communication|document)"
        r"|\bnda\b|non.disclosure|without prejudice"
        r")\b",
        "legal_or_confidential",
    ),
]

_RULES = tuple(
    (re.compile(pattern, re.IGNORECASE), reason)
    for pattern, reason in _RULES_RAW
)


def screen_metadata(sender: object, subject: object) -> tuple[Decision, str]:
    """Screen sender and subject metadata only; fail closed on missing/invalid input."""
    if (
        not isinstance(sender, str)
        or not sender.strip()
        or not isinstance(subject, str)
        or not subject.strip()
    ):
        return "REVIEW", "missing_or_invalid_metadata"

    text = f"{sender}\n{subject}".casefold()
    for pattern, reason in _RULES:
        if pattern.search(text):
            return "BLOCK", reason

    return "ALLOW_METADATA", "no_known_metadata_indicator"
