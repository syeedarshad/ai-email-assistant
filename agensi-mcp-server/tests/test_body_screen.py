"""Automated offline tests for agensi-mcp-server/body_screen.py (Stage 2).

Uses fictional test fixtures only. Verifies all 9 screening categories,
HTML/encoded/malformed bodies, fail-closed REVIEW/BLOCK behavior (safe_body is
strictly None), and false-positive exclusions.
"""

import base64
from pathlib import Path
import sys

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from body_screen import BodyScreenResult, screen_body  # noqa: E402


# ===========================================================================
# 1. Sensitive categories (all must BLOCK and never expose safe_body)
# ===========================================================================

@pytest.mark.parametrize("body", [
    "Your OTP is 482910. Do not share it with anyone.",
    "Use verification code 991204 to complete login.",
    "One-time passcode: 773102.",
    "Your 2FA authenticator code is 551029.",
    "482910 is your security code for sign-in.",
    "Enter your OTP to proceed with the login.",
])
def test_blocks_otp_and_authentication_codes(body):
    res = screen_body(body)
    assert res.decision == "BLOCK"
    assert res.category == "authentication_code"
    assert res.safe_body is None


@pytest.mark.parametrize("body", [
    "Security alert: A new sign-in was detected on your account from a new device.",
    "We noticed suspicious login activity on your account.",
    "Your account has been locked due to multiple failed login attempts.",
    "Fraud alert: unusual activity detected. If this wasn't you, contact support.",
    "Unauthorized access attempt from an unrecognized location.",
    "If you did not sign in recently, please secure your account.",
])
def test_blocks_security_alerts(body):
    res = screen_body(body)
    assert res.decision == "BLOCK"
    assert res.category == "security_alert"
    assert res.safe_body is None


@pytest.mark.parametrize("body", [
    "Your credit card ending in 4321 was charged $125.00.",
    "Transaction alert: Rs. 5,000 debited from your account.",
    "Payment receipt for order #9182 — payment confirmation enclosed.",
    "Payment failed: please update your card details.",
    "Your UPI transfer payment of INR 1,200 was successful.",
    "Refund processed to your original payment method.",
    "Please enter your CVV to verify the card.",
])
def test_blocks_payment_card_and_transactions(body):
    res = screen_body(body)
    assert res.decision == "BLOCK"
    assert res.category == "payment_card_transaction"
    assert res.safe_body is None


@pytest.mark.parametrize("body", [
    "Your monthly bank statement is now available.",
    "Account balance notification for your savings account.",
    "Your salary payslip for November is attached.",
    "Invoice #INV-2026-11 — amount due by Friday.",
    "Reminder: your loan EMI due date is approaching.",
    "Direct debit mandate updated for your banking profile.",
    "Please verify your IBAN and SWIFT code before transfer.",
])
def test_blocks_banking_and_financial_statements(body):
    res = screen_body(body)
    assert res.decision == "BLOCK"
    assert res.category == "banking_financial"
    assert res.safe_body is None


@pytest.mark.parametrize("body", [
    "Click the link below to reset your password.",
    "Your password has expired and must be updated.",
    "We received a forgot password request for your account.",
    "Please confirm your email address to complete registration.",
    "Verify your account to reactivate access.",
    "Your account has been locked — unlock your account here.",
])
def test_blocks_password_resets_and_recovery(body):
    res = screen_body(body)
    assert res.decision == "BLOCK"
    assert res.category == "password_recovery"
    assert res.safe_body is None


@pytest.mark.parametrize("body", [
    "Please complete your KYC verification before Friday.",
    "Upload your Aadhaar or PAN card for identity verification.",
    "Your tax return filing statement is ready.",
    "Passport verification is required to renew your profile.",
    "Provide your driver's license or national ID document.",
])
def test_blocks_kyc_and_identity_documents(body):
    res = screen_body(body)
    assert res.decision == "BLOCK"
    assert res.category == "kyc_identity"
    assert res.safe_body is None


@pytest.mark.parametrize("body", [
    "This email contains strictly confidential board materials.",
    "Notice of claim enclosed — legal notice requiring response.",
    "Please sign and return the attached NDA (non-disclosure agreement).",
    "Privileged and confidential attorney-client communication.",
    "Without prejudice: formal demand letter attached.",
])
def test_blocks_legal_and_confidential(body):
    res = screen_body(body)
    assert res.decision == "BLOCK"
    assert res.category == "legal_confidential"
    assert res.safe_body is None


@pytest.mark.parametrize("body", [
    "Employee record ID: 123-45-6789.",
    "Account number: 9876543210.",
    "Patient ID and medical record summary enclosed.",
    "Insurance policy claim number 445566 updated.",
])
def test_blocks_personal_sensitive_identifiers(body):
    res = screen_body(body)
    assert res.decision == "BLOCK"
    assert res.category == "personal_sensitive_id"
    assert res.safe_body is None


# ===========================================================================
# 2. Case sensitivity, HTML, encodings, mixed & ambiguous content
# ===========================================================================

def test_uppercase_and_mixed_case_blocked():
    res = screen_body("YOUR OTP IS 998877. DO NOT SHARE.")
    assert res.decision == "BLOCK"
    assert res.safe_body is None


def test_html_email_with_entities_and_tags_is_screened_and_blocked():
    html_body = (
        "<html><body><style>.x{color:red}</style>"
        "<p>Hello,</p><div>Your &#79;&#84;&#80; verification code is "
        "<b>482910</b>.</div></body></html>"
    )
    res = screen_body(html_body, content_type="text/html")
    assert res.decision == "BLOCK"
    assert res.category == "authentication_code"
    assert res.safe_body is None


def test_html_routine_email_strips_script_and_tags_on_allow():
    html_body = (
        "<html><body><script>alert('x')</script>"
        "<p>Hi team, here is the weekly documentation update for Q4.</p>"
        "</body></html>"
    )
    res = screen_body(html_body, content_type="text/html")
    assert res.decision == "ALLOW"
    assert res.safe_body == "Hi team, here is the weekly documentation update for Q4."
    assert "alert" not in res.safe_body


def test_base64_encoded_sensitive_body_is_decoded_and_blocked():
    secret_text = "Your bank statement is ready for download."
    b64 = base64.b64encode(secret_text.encode("utf-8")).decode("ascii")
    res = screen_body(b64, transfer_encoding="base64")
    assert res.decision == "BLOCK"
    assert res.category == "banking_financial"
    assert res.safe_body is None


def test_mixed_routine_and_sensitive_content_blocks_entire_body():
    body = (
        "Hi team, thanks for sending the Q4 project notes. "
        "Also, here is your verification code 123456 for the portal."
    )
    res = screen_body(body)
    assert res.decision == "BLOCK"
    assert res.safe_body is None
    assert "123456" not in res.reason


# ===========================================================================
# 3. Fail-closed REVIEW behavior (empty, malformed, unsupported, ambiguous)
# ===========================================================================

@pytest.mark.parametrize("bad_body", [None, "", "   ", "\n\t", "ok", 12345])
def test_empty_or_invalid_body_fails_closed_to_review(bad_body):
    res = screen_body(bad_body)  # type: ignore[arg-type]
    assert res.decision == "REVIEW"
    assert res.safe_body is None


def test_unsupported_charset_or_invalid_utf8_fails_closed():
    res_bad_bytes = screen_body(b"\xff\xfe\xfd", charset="utf-8")
    assert res_bad_bytes.decision == "REVIEW"
    assert res_bad_bytes.category == "unsupported_encoding"
    assert res_bad_bytes.safe_body is None

    res_bad_charset = screen_body(b"hello", charset="unknown-encoding-xyz")
    assert res_bad_charset.decision == "REVIEW"
    assert res_bad_charset.category == "unsupported_encoding"
    assert res_bad_charset.safe_body is None


def test_invalid_base64_or_unknown_transfer_encoding_fails_closed():
    res_b64 = screen_body("not_valid_base64!!!", transfer_encoding="base64")
    assert res_b64.decision == "REVIEW"
    assert res_b64.safe_body is None

    res_enc = screen_body("Hello world", transfer_encoding="x-custom-binary")
    assert res_enc.decision == "REVIEW"
    assert res_enc.safe_body is None


@pytest.mark.parametrize("ambiguous_body", [
    "Weekly update... [Message clipped]",
    "Please open the encrypted attachment for details.",
    "See the password-protected PDF for instructions.",
    "Hello\u200b team, please review.",
])
def test_ambiguous_or_obfuscated_content_fails_closed_to_review(ambiguous_body):
    res = screen_body(ambiguous_body)
    assert res.decision == "REVIEW"
    assert res.safe_body is None


# ===========================================================================
# 4. False-positive exclusions & ALLOW contract
# ===========================================================================

@pytest.mark.parametrize("routine_body", [
    "Hi team, here is the weekly documentation update. No action needed.",
    "Save 20% this weekend using promo code SAVE20 at checkout.",
    "Please enter your zip code on the shipping page to estimate delivery.",
    "Code review requested on pull request #42 for the docs module.",
    "New payment options are now available in our annual plan.",
    "Attached is the statement of work for the Q4 consulting milestone.",
    "Thank you for your application. Receipt of your application is confirmed.",
])
def test_routine_and_promotional_bodies_are_allowed_without_false_positive(routine_body):
    res = screen_body(routine_body)
    assert isinstance(res, BodyScreenResult)
    assert res.decision == "ALLOW"
    assert res.safe_body == routine_body
    assert "does not certify universal safety" in res.note
