"""Tests for agensi-skill/scripts/privacy_screen.py.

All tests are deterministic and offline. No Gmail connector, network request,
AI model, or external dependency is used.

Coverage areas:
  - OTP / authentication codes (multiple phrasings)
  - Password reset and account recovery
  - Financial indicators
  - Identity / KYC indicators
  - Security alerts and suspicious login
  - Legal and confidential
  - Case-insensitive matching
  - Missing, empty, None, and wrong-type metadata (all must REVIEW)
  - Malformed and non-object JSON (must REVIEW via CLI)
  - False-positive / allow cases: promotional codes, ordinary business mail
  - Output schema: every result carries 'decision' and 'reason'
"""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest


# ---------------------------------------------------------------------------
# Load the module under test from its file path so the test runner does not
# need the scripts/ directory on sys.path.
# ---------------------------------------------------------------------------
_SCRIPT = Path(__file__).parents[1] / "scripts" / "privacy_screen.py"
_SPEC = importlib.util.spec_from_file_location("privacy_screen", _SCRIPT)
privacy_screen = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(privacy_screen)
screen = privacy_screen.screen


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _run_cli(stdin_text):
    """Run privacy_screen.py as a subprocess and return parsed JSON output."""
    result = subprocess.run(
        [sys.executable, str(_SCRIPT)],
        input=stdin_text,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


# ===========================================================================
# Output schema
# ===========================================================================

class TestOutputSchema:
    """Every call must return a dict with 'decision' and 'reason'."""

    def test_allow_has_required_keys(self):
        result = screen("hello@example.com", "Project update")
        assert "decision" in result
        assert "reason" in result

    def test_block_has_required_keys(self):
        result = screen("alerts@bank.example", "Your OTP is 123456")
        assert "decision" in result
        assert "reason" in result

    def test_review_has_required_keys(self):
        result = screen("", "Subject")
        assert "decision" in result
        assert "reason" in result

    def test_allow_metadata_reason_string(self):
        result = screen("colleague@example.com", "Project status")
        assert result == {
            "decision": "ALLOW_METADATA",
            "reason": "no_known_metadata_indicator",
        }


# ===========================================================================
# OTP and authentication codes
# ===========================================================================

@pytest.mark.parametrize("sender,subject", [
    ("noreply@service.example", "Your OTP verification code"),
    ("noreply@service.example", "Your OTP is 482910"),
    ("auth@app.example", "One-time password for login"),
    ("auth@app.example", "One time passcode: 391847"),
    ("auth@app.example", "Your one-time PIN for checkout"),
    ("security@platform.example", "Your verification code"),
    ("security@platform.example", "Authentication code required"),
    ("security@platform.example", "Your authenticator code"),
    ("login@service.example", "Your sign-in code"),
    ("login@service.example", "Your login code for account access"),
    ("noreply@service.example", "Your access code"),
    ("noreply@service.example", "Your security code"),
    ("noreply@service.example", "Enter the code to continue"),
    ("noreply@service.example", "2FA required to sign in"),
    ("noreply@service.example", "MFA verification needed"),
    ("noreply@service.example", "Two-factor authentication required"),
    ("noreply@service.example", "Two-step verification for your account"),
    ("noreply@service.example", "2-step verification code"),
])
def test_blocks_authentication_codes(sender, subject):
    result = screen(sender, subject)
    assert result["decision"] == "BLOCK"
    assert result["reason"] == "authentication_code"


# ===========================================================================
# Password reset and account recovery
# ===========================================================================

@pytest.mark.parametrize("sender,subject", [
    ("no-reply@accounts.example", "Password reset request"),
    ("no-reply@accounts.example", "Reset your password"),
    ("no-reply@accounts.example", "Change your password"),
    ("no-reply@accounts.example", "Your password has expired"),
    ("no-reply@accounts.example", "Create a new password"),
    ("no-reply@accounts.example", "Forgot your password?"),
    ("no-reply@accounts.example", "Forgotten password recovery"),
    ("no-reply@accounts.example", "Confirm your email address"),
    ("no-reply@accounts.example", "Confirm your account"),
    ("no-reply@accounts.example", "Account verification required"),
    ("no-reply@accounts.example", "Verify your email"),
    ("no-reply@accounts.example", "Verify your account"),
    ("no-reply@accounts.example", "Verify your identity"),
    ("no-reply@accounts.example", "Activate your account"),
    ("no-reply@accounts.example", "Account activation link"),
    ("no-reply@accounts.example", "Reactivate your account"),
    ("no-reply@accounts.example", "Your account has been locked — unlock it here"),
])
def test_blocks_password_and_account_recovery(sender, subject):
    result = screen(sender, subject)
    assert result["decision"] == "BLOCK"
    assert result["reason"] == "password_account"


# ===========================================================================
# Financial indicators
# ===========================================================================

@pytest.mark.parametrize("sender,subject", [
    ("alerts@mybank.example", "Transaction notification"),
    ("noreply@bank.example", "Your bank statement is ready"),
    ("noreply@bank.example", "Account statement for November"),
    ("noreply@bank.example", "Financial statement available"),
    ("billing@service.example", "Invoice #INV-20241126"),
    ("billing@service.example", "Payment receipt for your order"),
    ("billing@service.example", "Payment confirmation — order #9182"),
    ("billing@service.example", "Payment failed — please update details"),
    ("billing@service.example", "Payment declined"),
    ("billing@service.example", "Payment overdue — action required"),
    ("hr@company.example", "Your payslip for November"),
    ("hr@company.example", "Pay slip ready to download"),
    ("hr@company.example", "Your salary credit notification"),
    ("cards@bank.example", "Credit card statement"),
    ("cards@bank.example", "Debit card transaction alert"),
    ("cards@bank.example", "Transaction alert: Rs 5,000 debited"),
    ("loans@bank.example", "Loan payment due reminder"),
    ("loans@bank.example", "EMI due on 1st December"),
    ("noreply@bank.example", "Wire transfer confirmation"),
    ("noreply@bank.example", "Auto-debit scheduled for tomorrow"),
    ("noreply@bank.example", "Direct debit mandate received"),
    ("noreply@bank.example", "NEFT transfer payment confirmation"),
    ("noreply@bank.example", "UPI payment receipt confirmed"),
    ("noreply@bank.example", "Refund processed to your account"),
    ("noreply@bank.example", "Account balance alert"),
    ("noreply@bank.example", "Payment due on your account"),
    ("noreply@bank.example", "Bank transfer details enclosed"),
    ("noreply@bank.example", "Statement of account for October"),
])
def test_blocks_financial_indicators(sender, subject):
    result = screen(sender, subject)
    assert result["decision"] == "BLOCK"
    assert result["reason"] == "financial"


# ===========================================================================
# Identity and KYC
# ===========================================================================

@pytest.mark.parametrize("sender,subject", [
    ("kyc@bank.example", "KYC update required"),
    ("kyc@bank.example", "Know Your Customer — documents needed"),
    ("noreply@tax.example", "Tax return filing reminder"),
    ("noreply@tax.example", "Your tax documents are ready"),
    ("noreply@tax.example", "Tax form available for download"),
    ("noreply@govt.example", "Identity verification required"),
    ("noreply@govt.example", "ID verification needed"),
    ("noreply@govt.example", "ID proof required for registration"),
    ("noreply@bank.example", "Aadhaar verification pending"),
    ("noreply@bank.example", "Aadhar update required"),
    ("noreply@bank.example", "PAN card verification required"),
    ("noreply@bank.example", "PAN number update needed"),
    ("noreply@govt.example", "Passport verification — renewal required"),
    ("noreply@govt.example", "Driving licence verification"),
    ("noreply@govt.example", "Driver's license update required"),
    ("noreply@govt.example", "National ID verification"),
    ("noreply@govt.example", "National identity document required"),
    ("noreply@ssa.example", "Social security number verification"),
    ("noreply@govt.example", "Birth certificate required for enrollment"),
    ("noreply@govt.example", "Voter ID verification"),
    ("noreply@govt.example", "Voter card update pending"),
])
def test_blocks_identity_kyc(sender, subject):
    result = screen(sender, subject)
    assert result["decision"] == "BLOCK"
    assert result["reason"] == "identity"


# ===========================================================================
# Security alerts and suspicious login
# ===========================================================================

@pytest.mark.parametrize("sender,subject", [
    ("security@service.example", "Security alert: new sign-in detected"),
    ("security@service.example", "Security notice: suspicious activity"),
    ("security@service.example", "Security warning on your account"),
    ("security@service.example", "Suspicious sign-in attempt"),
    ("security@service.example", "Suspicious login detected"),
    ("security@service.example", "Suspicious activity on your account"),
    ("security@service.example", "New device detected on your account"),
    ("security@service.example", "New login from unrecognized location"),
    ("security@service.example", "Sign-in from new location detected"),
    ("security@service.example", "Unusual activity detected"),
    ("security@service.example", "Unusual login detected"),
    ("security@service.example", "Unauthorized access attempt"),
    ("security@service.example", "Unauthorized sign-in detected"),
    ("security@service.example", "Account locked — verify your identity"),
    ("security@service.example", "Account suspended — action required"),
    ("security@service.example", "Account compromised — reset your password"),
    ("security@service.example", "Account disabled — contact support"),
    ("security@service.example", "Multiple failed login attempts"),
    ("security@service.example", "Multiple unsuccessful sign-in attempts"),
    ("security@service.example", "Failed login from unrecognized device"),
    ("security@service.example", "Unrecognized device added to your account"),
    ("security@service.example", "Location not recognized — was this you?"),
    ("security@service.example", "Device not recognized — verify sign-in"),
    ("fraud@bank.example", "Fraud alert on your account"),
    ("fraud@bank.example", "Fraud detected — please review your account"),
])
def test_blocks_security_alerts(sender, subject):
    result = screen(sender, subject)
    assert result["decision"] == "BLOCK"
    assert result["reason"] == "security_alert"


# ===========================================================================
# Legal and confidential
# ===========================================================================

@pytest.mark.parametrize("sender,subject", [
    ("legal@firm.example", "Legal notice — response required"),
    ("legal@firm.example", "Legal action — 7-day notice"),
    ("legal@firm.example", "Legal warning: outstanding balance"),
    ("legal@firm.example", "Legal demand letter"),
    ("court@jurisdiction.example", "Court order — compliance required"),
    ("court@jurisdiction.example", "Court summons — hearing date enclosed"),
    ("court@jurisdiction.example", "Court notice — case filing"),
    ("legal@firm.example", "Summons to appear"),
    ("legal@firm.example", "Subpoena — document production required"),
    ("legal@firm.example", "Cease and desist notice"),
    ("legal@firm.example", "Demand letter — final notice"),
    ("legal@firm.example", "Notice of claim — please review"),
    ("legal@firm.example", "Notice of default — urgent"),
    ("legal@firm.example", "Notice of termination"),
    ("legal@firm.example", "Arbitration notice — dispute reference"),
    ("legal@firm.example", "Arbitration demand received"),
    ("docs@company.example", "Confidential — please do not forward"),
    ("docs@company.example", "Strictly confidential — board materials"),
    ("docs@company.example", "Privileged and confidential — legal advice"),
    ("docs@company.example", "Privileged communication — attorney-client"),
    ("legal@company.example", "NDA — please sign and return"),
    ("legal@company.example", "Non-disclosure agreement for your review"),
    ("legal@company.example", "Without prejudice — settlement offer"),
])
def test_blocks_legal_and_confidential(sender, subject):
    result = screen(sender, subject)
    assert result["decision"] == "BLOCK"
    assert result["reason"] == "legal_or_confidential"


# ===========================================================================
# Case-insensitive matching
# ===========================================================================

class TestCaseInsensitive:

    def test_otp_uppercase(self):
        result = screen("NOREPLY@SERVICE.EXAMPLE", "YOUR OTP IS 123456")
        assert result["decision"] == "BLOCK"
        assert result["reason"] == "authentication_code"

    def test_otp_mixed_case(self):
        result = screen("noreply@service.example", "Your Verification Code")
        assert result["decision"] == "BLOCK"
        assert result["reason"] == "authentication_code"

    def test_financial_uppercase_invoice(self):
        result = screen("billing@company.example", "INVOICE #2024-001")
        assert result["decision"] == "BLOCK"
        assert result["reason"] == "financial"

    def test_legal_mixed_case(self):
        result = screen("legal@firm.example", "CONFIDENTIAL — Board Resolution")
        assert result["decision"] == "BLOCK"
        assert result["reason"] == "legal_or_confidential"

    def test_security_mixed_case(self):
        result = screen("security@app.example", "Security Alert: New Sign-In")
        assert result["decision"] == "BLOCK"
        assert result["reason"] == "security_alert"

    def test_kyc_uppercase(self):
        result = screen("kyc@bank.example", "KYC VERIFICATION REQUIRED")
        assert result["decision"] == "BLOCK"
        assert result["reason"] == "identity"


# ===========================================================================
# Missing, empty, None, wrong-type metadata — all must REVIEW (fail closed)
# ===========================================================================

class TestMissingAndInvalidMetadata:

    def test_empty_sender(self):
        assert screen("", "Project status")["decision"] == "REVIEW"

    def test_whitespace_only_sender(self):
        assert screen("   ", "Project status")["decision"] == "REVIEW"

    def test_empty_subject(self):
        assert screen("colleague@example.com", "")["decision"] == "REVIEW"

    def test_whitespace_only_subject(self):
        assert screen("colleague@example.com", "   ")["decision"] == "REVIEW"

    def test_none_sender(self):
        assert screen(None, "Project status")["decision"] == "REVIEW"

    def test_none_subject(self):
        assert screen("colleague@example.com", None)["decision"] == "REVIEW"

    def test_both_none(self):
        assert screen(None, None)["decision"] == "REVIEW"

    def test_integer_sender(self):
        assert screen(12345, "Project status")["decision"] == "REVIEW"

    def test_list_sender(self):
        assert screen(["sender@example.com"], "Subject")["decision"] == "REVIEW"

    def test_dict_subject(self):
        assert screen("sender@example.com", {"key": "value"})["decision"] == "REVIEW"

    def test_bool_sender(self):
        assert screen(True, "Subject")["decision"] == "REVIEW"

    def test_missing_metadata_reason(self):
        result = screen("", "Subject")
        assert result["reason"] == "missing_or_invalid_metadata"


# ===========================================================================
# CLI interface — malformed and non-object JSON
# ===========================================================================

class TestCLIInterface:

    def test_malformed_json_fails_closed(self):
        result = _run_cli("not json at all")
        assert result == {"decision": "REVIEW", "reason": "invalid_input"}

    def test_json_array_fails_closed(self):
        result = _run_cli('[{"sender": "a@b.com", "subject": "hi"}]')
        assert result == {"decision": "REVIEW", "reason": "invalid_input"}

    def test_json_string_fails_closed(self):
        result = _run_cli('"just a string"')
        assert result == {"decision": "REVIEW", "reason": "invalid_input"}

    def test_json_number_fails_closed(self):
        result = _run_cli("42")
        assert result == {"decision": "REVIEW", "reason": "invalid_input"}

    def test_empty_input_fails_closed(self):
        result = _run_cli("")
        assert result == {"decision": "REVIEW", "reason": "invalid_input"}

    def test_valid_cli_allow(self):
        result = _run_cli('{"sender": "colleague@example.com", "subject": "Project update"}')
        assert result == {"decision": "ALLOW_METADATA", "reason": "no_known_metadata_indicator"}

    def test_valid_cli_block(self):
        result = _run_cli('{"sender": "noreply@bank.example", "subject": "Your OTP is 123456"}')
        assert result["decision"] == "BLOCK"

    def test_valid_cli_review_empty_sender(self):
        result = _run_cli('{"sender": "", "subject": "Project update"}')
        assert result["decision"] == "REVIEW"


# ===========================================================================
# False-positive / allow cases
# Ordinary business and marketing messages that must NOT be blocked.
# ===========================================================================

class TestFalsePositives:

    def test_promotional_discount_code_not_otp(self):
        """'code SAVE50' in a promotional context must not trigger authentication_code."""
        result = screen("offers@example.com", "Save 50% with code SAVE50")
        assert result["decision"] == "ALLOW_METADATA"

    def test_zip_code_not_otp(self):
        result = screen("noreply@delivery.example", "Enter your zip code to track delivery")
        assert result["decision"] == "ALLOW_METADATA"

    def test_promo_code_not_otp(self):
        result = screen("deals@shop.example", "Use promo code WELCOME10 at checkout")
        assert result["decision"] == "ALLOW_METADATA"

    def test_qr_code_not_otp(self):
        result = screen("events@conference.example", "Your QR code for event entry")
        assert result["decision"] == "ALLOW_METADATA"

    def test_payment_options_not_financial(self):
        """'payment options' in a marketing context must not trigger financial."""
        result = screen("newsletter@saas.example", "New payment options now available")
        assert result["decision"] == "ALLOW_METADATA"

    def test_statement_of_work_not_financial(self):
        """'statement' alone must not trigger; only 'bank statement', 'account statement', etc."""
        result = screen("pm@consulting.example", "Statement of work — Q4 project")
        assert result["decision"] == "ALLOW_METADATA"

    def test_ordinary_receipt_not_financial(self):
        """'receipt of your application' is not a payment receipt."""
        result = screen("hr@company.example", "Receipt of your application — HR Team")
        assert result["decision"] == "ALLOW_METADATA"

    def test_passport_valid_travel_not_identity(self):
        """'passport' alone without verification context must not trigger."""
        result = screen("travel@agency.example", "Your passport to adventure — summer deals")
        assert result["decision"] == "ALLOW_METADATA"

    def test_account_newsletter_not_flagged(self):
        result = screen("news@saas.example", "Your monthly account digest")
        assert result["decision"] == "ALLOW_METADATA"

    def test_ordinary_project_email(self):
        result = screen("colleague@example.com", "Project status update")
        assert result["decision"] == "ALLOW_METADATA"

    def test_meeting_invite_not_flagged(self):
        result = screen("calendar@company.example", "Team sync — Thursday 3pm")
        assert result["decision"] == "ALLOW_METADATA"

    def test_job_offer_not_flagged(self):
        """Job offers require human approval (SKILL.md policy) but are not sensitive metadata."""
        result = screen("recruiting@company.example", "Job offer — Software Engineer")
        assert result["decision"] == "ALLOW_METADATA"

    def test_newsletter_not_flagged(self):
        result = screen("weekly@digest.example", "Your weekly industry digest")
        assert result["decision"] == "ALLOW_METADATA"

    def test_code_review_not_otp(self):
        """'code review' in a developer context must not trigger authentication_code."""
        result = screen("github@notifications.example", "Code review requested on PR #42")
        assert result["decision"] == "ALLOW_METADATA"

    def test_verification_in_non_sensitive_context(self):
        """'verified' in a social context (e.g. profile verified badge) should not trigger."""
        result = screen("notifications@social.example", "Your profile is now verified")
        # NOTE: 'verified' alone does not appear in rules; only paired forms do.
        # This test documents the current behavior; adjust if rules are tightened.
        assert result["decision"] == "ALLOW_METADATA"

    def test_allow_metadata_does_not_claim_body_safe(self):
        """Confirm the reason string makes no safety claim about the body."""
        result = screen("colleague@example.com", "Quick question")
        assert result["decision"] == "ALLOW_METADATA"
        assert result["reason"] == "no_known_metadata_indicator"
        # The reason string must not contain the word 'safe' or 'body'.
        assert "safe" not in result["reason"]
        assert "body" not in result["reason"]
