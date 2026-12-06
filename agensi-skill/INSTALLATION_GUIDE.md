# Installation Guide — AI Email Assistant (First-Time Buyer)

This guide walks a first-time user through installing the **AI Email Assistant** Agensi skill safely.

> [!CAUTION]
> **Start with a disposable test Gmail account.**  
> Live Gmail connector behaviour has not been verified in a live agent environment. Never connect your primary personal or work inbox first.

---

## Step 1: Download the Package

Download `ai-email-assistant.zip` from the Agensi marketplace listing (or `agensi-skill/dist/ai-email-assistant.zip` in the repository).

Confirm the archive contains `SKILL.md` at its root along with `README.md`, `scripts/privacy_screen.py`, `references/decision-policy.md`, and `references/compatibility-and-testing.md`.

---

## Step 2: Install the Skill in Your AI Agent

Follow your target AI agent's supported installation procedure for `SKILL.md` skill packages (for example, importing the ZIP or adding the extracted folder to your agent's skills directory).

> **Note:** Installing this skill does **not** grant Gmail access, Google Cloud credentials, or AI model API keys. You do not need to install the separate standalone Python application or set up Telegram.

---

## Step 3: Connect Gmail via Your Agent's Official Connector

If your agent supports an official Gmail connector:

1. Open your agent's connector/integrations settings.
2. Connect a **disposable test Gmail account** using the agent's standard OAuth consent flow.
3. Grant only the minimum permissions you are comfortable testing (start with **read-only** permissions if your agent allows granular scopes).

If your agent does not have a Gmail connector available, this skill cannot access your email.

---

## Step 4: Inspect Available Permissions & Capabilities

Start a session with the skill loaded and ask it to inspect your Gmail connector capabilities before reading any mail.

The agent should report which of the following are actually available at runtime:
- Metadata-only message listing/search (without bodies or snippets)
- Separate body retrieval (and whether a trusted private pre-screen path exists)
- Draft creation
- Sending replies
- Reading Sent mail or searching threads for verification

---

## Step 5: Start in Metadata-Only Mode

For your first session:
1. Choose a **narrow inbox scope** (for example: *unread messages from the last 24 hours*).
2. Keep **automatic sending disabled**.
3. Run metadata triage first so `scripts/privacy_screen.py` screens sender and subject lines locally.

---

## Why Live Body Processing and Sending Remain Disabled by Default

- **Pre-model privacy protection:** If an ordinary Gmail connector returns email bodies directly into the AI model's context window, a later local scan cannot undo that exposure. Therefore, unless your connector provides a verified trusted private pre-screen path *before* the model sees the body, the skill stays **metadata-only** and disables body summaries, content-based reply drafts, and automatic replies.
- **Unverified live sending:** Automatic and approved sending require verified send permissions, thread/Sent duplicate checks, and send-result verification. Until those capabilities are verified on your connector with disposable test messages, sending remains disabled or falls back to safe drafts/manual Gmail review.

