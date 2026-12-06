"""Deterministic pre-body screening for Gmail sender/subject metadata.

Reads one JSON object from stdin: {"sender": "...", "subject": "..."}.
Writes one JSON result to stdout. No network access or third-party packages.
This is a heuristic gate, not proof that message bodies contain no sensitive data.
"""

import json
import re
import sys


# ---------------------------------------------------------------------------
# Detection rules
#
# Each entry is (compiled_pattern, reason_string).
#
# Design principles:
#   - Use word boundaries (\b) to avoid substring collisions.
#   - Require contextual pairs where a single word is too common (e.g. "code",
#     "statement", "receipt") to prevent false positives on ordinary mail.
#   - ALLOW_METADATA means no indicator was found in metadata only.
#     It is not a declaration that the message body is safe.
#   - Rules are intentionally conservative: when in doubt, block rather than
#     allow; body exposure to the AI model cannot be undone.
#
# Rule ordering matters: the first matching rule wins.
# Order: authentication_code → security_alert → identity → password_account
#        → financial → legal_or_confidential
# This prevents a sender domain containing "bank" from shadowing a more
# specific category such as identity or security.
# ---------------------------------------------------------------------------

_RULES_RAW = [
    # ------------------------------------------------------------------
    # 1. Authentication codes — OTP, login codes, 2FA, MFA
    #    Avoid matching "promo code", "discount code", "zip code", etc.
    #    Require "one-time" to precede "code/passcode/pin", or use the
    #    specific compound phrases below.
    # ------------------------------------------------------------------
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
        r"|2fa"
        r"|mfa"
        r"|two.factor"
        r"|2.step verification"
        r"|two.step"
        r")\b",
        "authentication_code",
    ),

    # ------------------------------------------------------------------
    # 2. Security alerts and suspicious account access
    #    Placed before identity and financial so that "fraud@bank.example"
    #    or "account locked" subjects are not shadowed by the financial or
    #    password rules.
    # ------------------------------------------------------------------
    (
        r"\b("
        r"security alert"
        r"|security notice"
        r"|security warning"
        r"|suspicious (sign.?in|login|activity|access)"
        r"|new (login|sign.?in|device|location).{0,20}(detected|noticed|added|authorized)"
        r"|(login|sign.?in).{0,20}(new device|new location|unrecognized|unusual)"
        r"|unusual (activity|access|login|sign.?in)"
        r"|unauthorized (access|login|sign.?in|activity)"
        r"|account (locked|suspended|compromised|disabled|blocked)"
        r"|failed login"
        r"|failed sign.?in"
        r"|multiple (failed|unsuccessful) (login|sign.?in)"
        r"|unrecognized (device|location|login|sign.?in)"
        r"|fraud (alert|detected|warning|notice)"
        r"|device not recognized"
        r"|location not recognized"
        r")\b",
        "security_alert",
    ),

    # ------------------------------------------------------------------
    # 3. Identity verification and KYC
    #    Placed before financial so that "kyc@bank.example" sender domains
    #    containing "bank" do not trigger the financial rule first.
    # ------------------------------------------------------------------
    (
        r"\b("
        r"kyc"
        r"|know your customer"
        r"|aadhaar|aadhar"
        r"|passport (verification|update|expir|renewal|required)"
        r"|identity verification"
        r"|id verification"
        r"|id proof"
        r"|tax return"
        r"|tax (documents?|form|filing|statement)"
        r"|pan card"
        r"|pan number"
        r"|driving licen[cs]e"
        r"|driver.{0,4}licen[cs]e"
        r"|national id"
        r"|national identity"
        r"|social security (number|card|ssn)"
        r"|\bssn\b"
        r"|birth certificate"
        r"|voter id"
        r"|voter.{0,6}card"
        r")\b",
        "identity",
    ),

    # ------------------------------------------------------------------
    # 4. Password and account recovery
    #    Covers reset, expiry, creation, forgot, confirm-email, verify,
    #    activate, reactivate, and unlock flows.
    #    Note: individual alternatives are anchored with \b at their own
    #    boundaries rather than wrapping the whole group, to avoid a
    #    trailing \b breaking patterns that end mid-word (e.g. expir*ed).
    # ------------------------------------------------------------------
    (
        r"(?:"
        r"\b(password|passcode|passphrase)\b.{0,30}\b(reset|recover|change|temporary|update)\b"
        r"|\b(password|passcode|passphrase)\s+\S*expir"      # password expired / expiring
        r"|\b(reset|recover|change|update)\b.{0,30}\b(password|passcode|passphrase)\b"
        r"|\bforgot\b.{0,10}\bpassword\b"
        r"|\bforgotten\b.{0,10}\bpassword\b"
        r"|\bcreate\b.{0,15}\bnew\b.{0,10}\bpassword\b"
        r"|\bconfirm\b.{0,10}\b(email|account)\b"
        r"|\baccount\b.{0,10}\b(verification|verified|activate|activation|reactivat)\b"
        r"|\bactivate\b.{0,10}\baccount\b"
        r"|\breactivate\b.{0,10}\baccount\b"
        r"|\bverify\b.{0,10}\b(email|account|identity)\b"
        r"|\baccount\b.{0,40}\bunlock\b"                     # "account has been locked — unlock"
        r"|\bunlock\b.{0,10}\baccount\b"
        r"|\bpassword\b.{0,15}\bexpir"                       # "password has expired/expiring"
        r")",
        "password_account",
    ),

    # ------------------------------------------------------------------
    # 5. Banking and financial
    #    Require specific financial nouns; "payment" alone is too broad
    #    (e.g. "payment options available"), so pair it with an action/noun.
    # ------------------------------------------------------------------
    (
        r"\b(my)?bank\b"
        r"|\bbanking\b"
        r"|\bcredit card\b"
        r"|\bdebit card\b"
        r"|\btransaction (alert|notification|receipt|detail|statement|history)\b"
        r"|\baccount balance\b"
        r"|\bpayment due\b"
        r"|\bpayment (receipt|confirmation|failed|declined|overdue|reminder|processed|successful)\b"
        r"|\bsalary\b|\bpayslip\b|\bpay slip\b|\bpay stub\b"
        r"|\binvoice\b"
        r"|\bbank (statement|transfer|mandate|details)\b"
        r"|\baccount statement\b"
        r"|\bwire transfer\b"
        r"|\bemi\b|\bloan (statement|due|overdue|payment|reminder|disburse)\b"
        r"|\brefund (processed|issued|initiated|status)\b"
        r"|\bauto.?debit\b|\bstanding order\b|\bdirect debit\b"
        r"|\b(neft|rtgs|imps|upi).{0,20}(transfer|payment|receipt|confirm|fail|success)\b"
        r"|\b(transfer|payment).{0,20}(neft|rtgs|imps|upi)\b"
        r"|\bstatement of account\b"
        r"|\bfinancial statement\b",
        "financial",
    ),

    # ------------------------------------------------------------------
    # 6. Legal and confidential
    # ------------------------------------------------------------------
    (
        r"\b("
        r"legal notice"
        r"|legal action"
        r"|legal (warning|demand|letter)"
        r"|court order"
        r"|court (summons|notice|filing)"
        r"|summons|subpoena"
        r"|cease and desist"
        r"|demand letter"
        r"|notice of claim"
        r"|notice of default"
        r"|notice of termination"
        r"|arbitration (notice|demand|proceeding)"
        r"|confidential( and proprietary)?"
        r"|strictly confidential"
        r"|privileged (and confidential|communication|document)"
        r"|\bnda\b"
        r"|non.disclosure"
        r"|without prejudice"
        r")\b",
        "legal_or_confidential",
    ),
]

# Compile patterns once at import time for efficiency.
RULES = tuple(
    (re.compile(pattern, re.IGNORECASE), reason)
    for pattern, reason in _RULES_RAW
)


def screen(sender, subject):
    """Screen sender and subject metadata only.

    Returns a dict with keys 'decision' and 'reason'.

    Decisions:
        BLOCK          — a known sensitive indicator was found in metadata.
        REVIEW         — metadata is missing, empty, or invalid; fail closed.
        ALLOW_METADATA — no known sensitive indicator found in metadata.
                         This does NOT mean the message body is safe.
    """
    if (
        not isinstance(sender, str)
        or not sender.strip()
        or not isinstance(subject, str)
        or not subject.strip()
    ):
        return {"decision": "REVIEW", "reason": "missing_or_invalid_metadata"}

    text = f"{sender}\n{subject}".casefold()
    for pattern, reason in RULES:
        if pattern.search(text):
            return {"decision": "BLOCK", "reason": reason}

    return {"decision": "ALLOW_METADATA", "reason": "no_known_metadata_indicator"}


def main():
    try:
        item = json.load(sys.stdin)
        if not isinstance(item, dict):
            raise ValueError("input must be a JSON object")
        result = screen(item.get("sender"), item.get("subject"))
    except Exception:
        result = {"decision": "REVIEW", "reason": "invalid_input"}
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
