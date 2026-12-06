# AI Email Assistant — Agensi Marketplace Listing Draft

> [!IMPORTANT]
> **Draft Status — Not Submitted / Not Published**  
> Live Gmail connector integration, pre-model body screening, and end-to-end sending have **not** been tested in a live Gmail-connected agent environment. Do not publish this listing as live-verified until the checks in `COMPATIBILITY_TEST_PLAN.md` pass.

---

## Product Name

**AI Email Assistant**

## Short Tagline

Privacy-first Gmail triage, routine reply drafting, and approval-bound sending for compatible AI agents.

## Short Description

Triages Gmail through your agent's existing Gmail connector using deterministic metadata screening before any body access, enforces explicit human approval for personal decisions, and restricts automatic replies to verified low-risk routine messages.

---

## Full Product Description

**AI Email Assistant** (`v0.1.1`) is an Agensi skill package designed to help AI agents triage Gmail safely without requiring you to set up Google Cloud projects, OAuth credential files, external API keys, or third-party bots.

Instead of blindly feeding raw emails into an AI model, the skill enforces a strict **privacy-before-model gate**:

1. **Metadata-first triage:** Inspects only sender and subject metadata using an offline deterministic Python script (`scripts/privacy_screen.py`) before any message body is requested.
2. **Sensitive-category blocking:** Automatically blocks known OTPs, authentication codes, password resets, banking/financial alerts, KYC/identity documents, security warnings, and legal/confidential notices at the metadata stage.
3. **Conservative body protection:** Full message bodies are only retrieved if your agent's Gmail connector provides a trusted private pre-screen path before model context exposure. If your connector exposes raw bodies directly to the model, the skill remains **metadata-only** and directs you to Gmail.
4. **Controlled autonomy & human approval:** Routine factual replies can be sent automatically only when all nine safety conditions are met (including explicit session-level opt-in). Interviews, meetings, scheduling, commitments, and ambiguous messages always require explicit, exact-reply human approval.

### Verified Behaviour vs. Remaining Limitations

- **Verified offline (300 automated tests):** 178 `agensi-skill` deterministic metadata-screening tests + 122 `agensi-mcp-server` privacy, MIME, approval, duplicate, and real `stdio` MCP tests.
- **Verified live on a disposable test Gmail account (via companion `agensi-mcp-server`):** Metadata-only retrieval (`format="metadata"`), metadata-first `BLOCK` on OTP/bank emails with zero `format="full"` calls, local body screening (`ALLOW` on routine email), thread-bound draft creation, 5-field approval binding & edit invalidation, and a single controlled synthetic self-send verified in Sent mail.
- **Not verified / Disabled:** Live automatic sending remains **disabled** (`auto_send_enabled=False`) and untested; external buyer-laptop testing is not yet performed; and the stock Antigravity `gmail` plugin CLI (`v0.0.7`) is incompatible for metadata-only/pre-model body screening without a private screening boundary.

---

## Main Features

- **Offline Metadata Privacy Screen (`scripts/privacy_screen.py`):** Zero-dependency Python script with 6 ordered detection categories (`authentication_code`, `security_alert`, `identity`, `password_account`, `financial`, `legal_or_confidential`) and fail-closed `REVIEW` fallback.
- **Runtime Connector Capability Discovery:** Inspects your agent's actual exposed Gmail tools and permission scopes rather than assuming hardcoded tool names.
- **Metadata-Only Safe Fallback:** Refuses to fetch bodies or snippets when a connector lacks a trusted private pre-screen path, preventing accidental exposure of sensitive body content to an AI model.
- **3-Bullet Summaries & Priority Triage (when safely supported):** Summarizes key info, requested action, and deadlines; classifies into `IMPORTANT`, `PROMOTION`, `SOCIAL`, `SPAM`, or `UPDATES` with priority `1–10`.
- **Approval-Bound Reply Workflow:** Binds every approval to the exact source message ID, thread ID, recipient address, reply text, and active action. Editing a reply voids prior approval and requires fresh confirmation; ambiguous replies (`"looks good"`, `"okay"`) do not authorize sending.
- **Duplicate-Send & Timeout Safety:** Checks both the thread/Sent mail and conversation action record before sending, and prohibits blind retries after timeouts or uncertain send results.

---

## Intended Users

- Professionals and builders using an Agensi-compatible AI agent with a supported Gmail connector who want structured inbox triage without exposing sensitive emails to an LLM.
- Users who want explicit human-in-the-loop control over scheduling, interviews, and commitments, with optional session-level automation only for verified routine acknowledgements.
- Evaluators and early testers willing to validate connector compatibility on a **disposable test Gmail account** before using it on a primary inbox.

---

## Example Use Cases

1. **Safe Inbox Triage:** Scan unread inbox metadata, block OTP/bank/security emails before body retrieval, and review non-sensitive items first.
2. **Drafting & Approval for Decisions:** Prepare a reply to a meeting or interview request, review the exact recipient, thread, and full reply text, and approve or edit before anything is sent.
3. **Controlled Routine Acknowledgements (when supported & opted in):** Enable automatic sending for the current session to acknowledge simple, verified factual messages once all nine safety gates pass.

---

## Installation Instructions

1. Download `ai-email-assistant.zip`.
2. Load or install the skill in an AI agent that supports `SKILL.md` (see `INSTALLATION_GUIDE.md` for step-by-step details).
3. Connect Gmail using your agent's official Gmail connector consent flow — start with a **disposable test Gmail account**.
4. Confirm a narrow inbox scope (e.g., unread messages from the last 24 hours) and start in **metadata-only mode** with automatic sending disabled.

---

## Requirements and Compatibility

- **Agent requirement:** An AI agent that supports the `SKILL.md` specification and Python script execution (`scripts/privacy_screen.py` uses Python standard library only).
- **Gmail connector requirement:** An agent-provided Gmail connector. Compatibility varies by agent and connector; universal compatibility is **not** claimed.
- **No external setup required by the skill:** No Google Cloud project, OAuth JSON files, standalone app installation, Telegram bot, or separate AI API keys are required.
- **Current test status:** Offline deterministic screening is tested (178/178 passing). Live Gmail connector behaviour has **not** been tested in a live agent environment.

---

## Privacy and Security Explanation

- `privacy_screen.py` evaluates **sender and subject metadata only**.
- An `ALLOW_METADATA` result means only that no configured sensitive pattern matched the sender or subject — **it does not prove the email body is safe**.
- Full bodies are never supposed to enter AI model context unless your connector routes them through a genuinely trusted private pre-screen before model exposure. On ordinary connectors where tool outputs go straight to the model, this skill stays **metadata-only** and cannot provide body summaries, content-based reply drafts, or automatic replies.
- Attachments are never requested or processed.

---

## Known Limitations

- **Live Gmail integration is untested:** Connector schemas, metadata/body separation, private pre-screening, live approval flows, duplicate checks, and send confirmation have not yet been verified against a live Gmail connector.
- **Metadata-only mode on ordinary connectors:** If your connector cannot privately pre-screen bodies before model exposure, body summaries, content-based replies, and automatic replies will remain unavailable.
- **English-focused heuristics:** `privacy_screen.py` matches common English-language patterns; non-English OTPs or unlisted regional document terms may not be flagged by metadata alone.
- **No attachments:** Attachment reading and processing are intentionally disabled.

---

## Support Information

- **Repository & Issues:** `https://github.com/syeedarshad/ai-email-assistant`
- **Included Reference Docs:** `README.md`, `references/decision-policy.md`, `references/compatibility-and-testing.md`
- **Testing Guide:** `COMPATIBILITY_TEST_PLAN.md` (for buyers/testers validating a live connector with a disposable test account)

---

## Frequently Asked Questions (FAQ)

### 1. Does it work with every AI agent?
No. It requires an AI agent that supports `SKILL.md`, can run local Python standard-library scripts (`scripts/privacy_screen.py`), and provides its own Gmail connector. Behaviour depends on the capabilities and scopes exposed by your specific agent's connector.

### 2. Does it require Gmail?
Yes. The workflow is designed around Gmail concepts (message IDs, thread IDs, labels, Sent mail, and your agent's Gmail connector). Installing the skill itself does not grant Gmail access.

### 3. Does it send emails automatically?
Automatic sending is supported **only** when all nine conditions in `SKILL.md` are met — including your explicit session-level opt-in, a confirmed private pre-screen path, verified send permission, routine/factual content, duplicate-send checks, and a verifiable send result. By default, and whenever any condition is missing or uncertain, it does not send automatically.

### 4. Are OTP and banking emails sent to external AI?
The skill is specifically designed to prevent that. `privacy_screen.py` runs on sender/subject metadata first and returns `BLOCK` for known OTP, authentication, banking, financial, identity/KYC, security alert, and legal/confidential indicators so their bodies are never requested. However, if a connector exposes raw bodies to the model before private screening, the skill cannot guarantee body privacy and stays metadata-only instead.

### 5. Does it require API keys?
No. It uses the AI model and Gmail connector already provided by your agent. You do not need to supply OpenRouter, OpenAI, Gemini, Google Cloud OAuth, or Telegram credentials.

### 6. Is live Gmail integration verified?
No. Offline metadata screening (178 tests) and packaging have been verified locally, but live Gmail connector discovery, pre-model body screening, drafting, sending, duplicate checks, and conversational approval have **not** been tested in a live Gmail-connected agent yet.

---

## Pricing Recommendation (Proposal Only)

> [!NOTE]
> The following is a **launch pricing proposal** only — not a confirmed Agensi platform rule or pricing policy.

### Option A: Free Launch (Recommended for Initial Release)
- **Suggested Price:** **\$0 (Free)** during initial validation.
- **Why:** Live Gmail connector compatibility across buyer agents has not yet been verified. Offering the skill free initially sets honest expectations, encourages early adopters to test with a disposable Gmail account using `COMPATIBILITY_TEST_PLAN.md`, and avoids charging buyers while live connector verification is still pending.

### Option B: Paid Launch (Recommended Only After Live Verification)
- **Suggested Price Proposal:** **\$9 – \$19 one-time** (or equivalent introductory tier) *only after* live compatibility testing passes on at least one Agensi-supported Gmail connector and `compatibility-and-testing.md` is updated with verified results.
- **Why:** Once live metadata/body separation, approval binding, and duplicate-send safety are proven in a real agent, a modest one-time price reflects the value of the privacy-first architecture and safety guardrails without creating high-friction subscription expectations.

