<div align="center">

<img src="assets/screenshots/dashboard.png" alt="AI Email Assistant" width="85%"/>

# AI Email Assistant — Human-in-the-Loop Email Automation

**Intelligent Gmail automation with a human-in-the-loop safety layer**

[![Python](https://img.shields.io/badge/Python-3.13+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Gmail API](https://img.shields.io/badge/Gmail-OAuth2-EA4335?style=flat-square&logo=gmail&logoColor=white)](https://developers.google.com/gmail/api)
[![OpenRouter](https://img.shields.io/badge/OpenRouter-GPT--4o--mini-412991?style=flat-square&logo=openai&logoColor=white)](https://openrouter.ai)
[![Telegram](https://img.shields.io/badge/Telegram-Bot_API-2CA5E0?style=flat-square&logo=telegram&logoColor=white)](https://core.telegram.org/bots/api)
[![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io)
[![License](https://img.shields.io/badge/License-MIT-22C55E?style=flat-square)](LICENSE)

Reads, classifies, and summarizes incoming Gmail — then decides whether to auto-reply or route to a human via Telegram. Sensitive content (OTPs, bank alerts) is detected, masked, and never auto-replied. A real-time Streamlit dashboard tracks everything.

[Quick Start](#-quick-start) · [Features](#-features) · [Architecture](#️-architecture) · [Agensi & MCP](#-agensi-skill--privacy-gated-mcp-server) · [Screenshots](#-screenshots) · [Demo](#-demo)

</div>

---

## Key Highlights

✅ Gmail OAuth2 Authentication

✅ AI Email Classification & Summarization

✅ Human Decision Detection Layer

✅ Sensitive Email Protection (OTP & Banking Alerts)

✅ Telegram Approval Workflow

✅ Professional AI Reply Generation

✅ Real-Time Streamlit Dashboard

✅ SQLite Persistence & Analytics

✅ Agensi Marketplace Skill (`agensi-skill/`) & Local Privacy-Gated MCP Server (`agensi-mcp-server/`)

---

## Why This Project?

Most email assistants automatically generate and send replies.

This system introduces a Human Decision Detection Layer that prevents AI from making personal commitments, confirming availability, or answering questions that require user knowledge without explicit approval.

The result is safer and more trustworthy email automation.

---

## Demo

<div align="center">
<img src="assets/demo.gif" alt="AI Email Assistant Demo" width="300"/>

*Gmail fetch → AI classification → Sensitive masking → Telegram approval → Dashboard update*
</div>

---

## Features

### AI Processing Pipeline
- **Classification** — routes each email into IMPORTANT / SPAM / PROMOTION / SOCIAL / UPDATES / SENSITIVE
- **Summarization** — 3-bullet summaries via GPT-4o-mini
- **Priority Scoring** — urgency score 1–10 with action-required detection
- **Reply Generation** — context-aware professional drafts

### Human Decision Guard
The most critical safety layer. Before auto-sending any reply to an IMPORTANT email, a two-layer detector (20+ regex patterns + LLM fallback) checks whether the email requires a personal decision:

| Requires Human | Auto-Reply Allowed |
|---|---|
| "Did you complete the project?" | "Your access request has been approved." |
| "Can you attend tomorrow at 7:30?" | "Here is the meeting link." |
| "Are you interested in joining our team?" | "Your order has been shipped." |
| "What do you think about the proposal?" | Weekly newsletter / digest |

When flagged, a Telegram message is sent with the AI draft and three inline buttons — **✅ Send Draft · ✏️ Edit Reply · ❌ Ignore** — and nothing is sent until you decide.

### Sensitive Email Detection
Two-layer detection (40+ regex patterns + LLM deep scan) covering OTPs, bank alerts, password resets, login alerts, card alerts, fraud alerts, KYC, and legal notices.

- Codes are masked (`482917` → `[CODE MASKED]`) before storage, AI processing, or Telegram
- Category forced to SENSITIVE, priority forced to HIGH
- Auto-reply permanently blocked — Telegram notifies you to open Gmail directly

### Dashboard & Monitoring
- 6 KPI cards: Total · Pending · Approved · Auto-Sent · Sensitive · Ignored
- Plotly charts: category donut, reply-status breakdown, processing timeline
- 7 tabs: Emails · Pending · Sensitive · Replies · Analytics · Detail
- Polls Gmail every 60 seconds automatically

---

## Architecture

```
Gmail Inbox (OAuth2)
        │
        ▼
 Email Fetch & Parse
        │
        ▼
 Sensitive Detector
        │
        ▼
 AI Processing Pipeline
 ├─ Summarizer
 ├─ Classifier
 ├─ Priority Analyzer
 ├─ Decision Detector
 └─ Reply Generator
        │
   ┌────┴────┐
   ▼         ▼
Auto      Human Approval
Reply      (Telegram)
   │         │
   └────┬────┘
        ▼
 SQLite Storage
        │
        ▼
 Streamlit Dashboard
```

---

## Screenshots

<div align="center">

<img src="assets/screenshots/dashboard.png" width="850"/>
<em>Dashboard — KPI cards, system status, tech stack</em>

<br/><br/>

<img src="assets/screenshots/recent-emails.png" width="850"/>
<em>Emails tab — category chart and color-coded cards with priority badges</em>

<br/><br/>

<img src="assets/screenshots/sensitive.png" width="850"/>
<em>Sensitive tab — codes masked, auto-reply blocked</em>

<br/><br/>

<img src="assets/screenshots/pending.png" width="850"/>
<em>Pending tab — AI draft shown, Telegram action buttons, flagging reason</em>

<br/><br/>

<img src="assets/screenshots/analytics.png" width="850"/>
<em>Analytics tab — distributions, timeline, full stats grid</em>

<br/><br/>

<img src="assets/screenshots/telegram.jpeg" width="850"/>
<em>Telegram approval flow — inline buttons for each pending email</em>

</div>

---

## Quick Start

**Prerequisites:** Python 3.13+, a Gmail account, an [OpenRouter API key](https://openrouter.ai/keys), and a Telegram bot (via [@BotFather](https://t.me/BotFather)).

```bash
git clone https://github.com/syeedarshad/ai-email-assistant.git
cd ai-email-assistant

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

**Gmail API setup:**
1. [Google Cloud Console](https://console.cloud.google.com) → create project → enable Gmail API
2. Credentials → OAuth 2.0 Client ID → Desktop App → download JSON
3. Rename to `credentials.json`, place in project root

**Environment:**
```bash
cp .env.example .env
```

```env
OPENROUTER_API_KEY=sk-or-v1-your-key
TELEGRAM_BOT_TOKEN=1234567890:your-token
TELEGRAM_CHAT_ID=123456789
YOUR_NAME=Your Name
YOUR_ASSISTANT_NAME=AI Assistant
```

**Verify setup:**
```bash
python setup_check.py
```

**Authenticate Gmail (one-time browser flow):**
```bash
python auth/gmail_auth.py
```

---

## Running

```bash
# Single run
python main.py

# Continuous monitoring (production)
python monitor.py                    

# Dashboard
streamlit run dashboard/app.py  
```

---

## Database Schema

```sql
CREATE TABLE processed_emails (
    id              TEXT PRIMARY KEY,   -- Gmail message ID
    sender          TEXT,
    sender_email    TEXT,
    subject         TEXT,
    summary         TEXT,               -- AI-generated bullets
    category        TEXT,               -- IMPORTANT / SPAM / etc
    sensitive_type  TEXT,               -- OTP / BANK_ALERT / etc
    is_sensitive    INTEGER DEFAULT 0,
    priority        TEXT,               -- "8/10 | HIGH | ACTION: YES"
    reply_draft     TEXT,
    sent_reply      INTEGER DEFAULT 0,
    reply_status    TEXT DEFAULT 'AUTO_SENT',  -- see below
    decision_reason TEXT,
    decision_by     TEXT,               -- "regex" | "llm" | "default"
    processed_at    TEXT                -- ISO 8601
);
```

| `reply_status` | Meaning |
|---|---|
| `AUTO_SENT` | Replied automatically |
| `PENDING_APPROVAL` | Awaiting Telegram decision |
| `APPROVED` | Approved and sent via Telegram |
| `IGNORED` | User chose not to reply |

---

## Configuration

| Variable | Default | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | — | OpenRouter API key |
| `TELEGRAM_BOT_TOKEN` | — | Bot token from @BotFather |
| `TELEGRAM_CHAT_ID` | — | Your personal chat ID |
| `MAX_EMAILS_PER_FETCH` | `5` | Emails per cycle |
| `MONITOR_INTERVAL_SECONDS` | `60` | Poll interval |
| `AUTO_REPLY_CATEGORIES` | `IMPORTANT` | Categories eligible for auto-reply |
| `REPLY_TONE` | `professional` | `professional` / `casual` / `brief` |
| `GMAIL_FETCH_QUERY` | `is:unread` | Gmail search filter |

---

## Tests

```bash
pip install pytest pytest-mock
pytest tests/ -v
# 17 passed in 6.77s~
```

Covers: regex OTP/bank detection, code masking, LLM-fallback safe mode, human-decision regex triggers, auto-reply allowlist, and subtle LLM-caught cases.

---

## Security

| Concern | Mitigation |
|---|---|
| Gmail credentials | `credentials.json` + `token.json` in `.gitignore` |
| API keys | Environment variables only |
| OTP / bank codes | Masked before storage, AI calls, or Telegram |
| Auto-reply safety | 3 gates: category · email validation · no-reply detection |
| Personal decisions | Human Decision Layer blocks all commitment-related replies |

The AI will **never** automatically claim you completed a task, accept a meeting invite, confirm attendance, state your availability, share your opinion, or make a commitment on your behalf.

---

## Tech Stack

| Layer | Technology |
|---------|------------|
| Language | Python |
| Email | Gmail API |
| AI | OpenRouter GPT-4o-mini |
| Notifications | Telegram Bot API |
| Database | SQLite |
| Dashboard | Streamlit + Plotly |
| Authentication | OAuth2 |
| Storage | Local DB |

## Future Improvements

- [ ] Gmail Push Notifications via Pub/Sub (replace polling)
- [ ] Email thread context for smarter reply continuity
- [ ] Parallel AI processing (3× faster per email)
- [ ] Daily Telegram digest report
- [ ] PostgreSQL migration for multi-user support
- [ ] Docker + Railway/Render deployment
- [ ] Web-based approval interface (alternative to Telegram)
- [ ] Google Calendar Integration
- [ ] Smart Availability Detection
- [ ] Voice Approval Through Telegram
- [ ] Multi-User Support

---

## What This Demonstrates

| Area | Implementation |
|---|---|
| AI System Design | Modular LLM pipeline with 6 specialized processors |
| Human-in-the-Loop Safety | Two-layer decision detection preventing unauthorized AI actions |
| OAuth2 Integration | Gmail token lifecycle with silent auto-refresh |
| Secure Data Handling | Code masking, zero raw-code storage |
| Workflow Orchestration | Multi-step approval across Telegram + Gmail + SQLite |
| Production Architecture | Repository pattern, rotating logs, migration-ready DB schema |

---

## Project Structure
```text
ai-email-assistant/
├── ai_processing/
│   ├── __init__.py
│   ├── classifier.py              # Email category classification
│   ├── decision_detector.py       # Human Decision Detection Layer
│   ├── priority_analyzer.py       # Urgency & priority scoring
│   ├── reply_generator.py         # AI reply generation
│   ├── sensitive_detector.py      # Sensitive email detection + masking
│   └── summarizer.py              # AI email summarization
│
├── auth/
│   └── gmail_auth.py              # Gmail OAuth2 authentication
│
├── dashboard/
│   ├── __init__.py
│   └── app.py                     # Streamlit analytics dashboard
│
├── database/
│   ├── __init__.py
│   └── db_manager.py              # SQLite database management
│
├── drafts/
│   ├── __init__.py
│   ├── gmail_draft_creator.py     # Gmail draft creation
│   ├── gmail_sender.py            # Safe email sending
│   └── pending_edits.json         # Telegram edit workflow state
│
├── email_engine/
│   ├── __init__.py
│   ├── fetcher.py                 # Gmail API email retrieval
│   └── parser.py                  # MIME parsing & content extraction
│
├── notifications/
│   ├── __init__.py
│   ├── telegram_service.py        # Telegram notifications
│   └── telegram_approval.py       # Approval workflow & inline buttons
│
├── storage/
│   ├── __init__.py
│   └── data_store.py              # Data access abstraction layer
│
├── tests/
│   ├── __init__.py
│   └── test_sensitive_detector.py # Sensitive detection tests
│
├── utils/
│   ├── __init__.py
│   └── logger.py                  # Logging configuration
│
├── assets/
│   ├── demo.gif
│   └── screenshots/
│       ├── dashboard.png
│       ├── recent-emails.png
│       ├── sensitive.png
│       ├── pending.png
│       ├── analytics.png
│       └── telegram.jpeg
│
├── agensi-skill/                  # Agensi marketplace skill package (SKILL.md + metadata privacy screen)
├── agensi-mcp-server/             # Companion local stdio MCP server with pre-model body screening
├── main.py                        # Main processing pipeline
├── monitor.py                     # Continuous email monitoring
├── setup_check.py                 # Environment verification
├── requirements.txt
├── README.md
├── LICENSE
├── .env.example
└── .gitignore
```
---

## Agensi Skill & Privacy-Gated MCP Server

In addition to the standalone Telegram + Streamlit application above, this repository includes two companion components for AI-agent ecosystems (such as **Antigravity** and **Agensi**):

### 1. [`agensi-skill/`](agensi-skill/README.md) — Agensi Marketplace Skill Package
A portable `SKILL.md` package with deterministic metadata screening and strict approval/sending guardrails. Buyers use their own AI agent's Gmail connector and model—no OpenRouter key, Telegram bot, or standalone app setup is required.

- **Metadata-First Privacy Gate (`scripts/privacy_screen.py`):** Screens `sender` and `subject` locally across 6 ordered categories (`authentication_code`, `security_alert`, `identity`, `password_account`, `financial`, `legal_or_confidential`) and fails closed (`REVIEW`) on missing or malformed metadata.
- **Pre-Model Body Protection:** Never requests email bodies on `BLOCK`/`REVIEW`, and stays strictly **metadata-only** unless the connector provides a trusted private pre-screen before model context exposure.
- **5-Field Conversational Approval Binding:** Binds approvals to `message_id`, `thread_id`, exact `recipient`, exact `reply_text`, and `approval_id`; editing a reply voids prior approval, ambiguous replies (`"looks good"`, `"okay"`) do not authorize sending, and duplicate/timeout checks fail closed.

### 2. [`agensi-mcp-server/`](agensi-mcp-server/README.md) — Companion Local `stdio` MCP Server
An isolated local Python `stdio` MCP server (`MCPServer` / `mcp`) that enforces pre-model privacy **structurally at the MCP protocol boundary** (exposing zero unrestricted body-reading tools):

| MCP Tool | Purpose |
|---|---|
| `server_health` | Reports server status, version, provider mode, and `auto_send_enabled: false`. |
| `list_screened_metadata` | Fetches Gmail `format="metadata"` headers only (`From`, `Subject`, `Date`) and runs local screening (zero snippets, bodies, or attachments). |
| `read_screened_body` | Checks `format="metadata"` first (zero `format="full"` calls on `BLOCK`/`REVIEW`); for `ALLOW_METADATA`, decodes MIME locally (`mime_utils.py`) and runs `body_screen.py` before returning `safe_body` (returns `null` on `BLOCK`/`REVIEW`). |
| `create_draft` | Creates thread-bound drafts (`threadId`, `In-Reply-To`, `References`). |
| `prepare_reply_approval` / `edit_reply_approval` | Creates 5-field SHA-256 bound approvals and invalidates prior approvals on edit. |
| `send_approved_reply` / `verify_sent` | Requires `confirm=True`, checks Sent mail + local ledger for duplicates, refuses blind retries on timeout, and verifies delivery in Sent. |

### Quick Setup (`agensi-mcp-server/`)

```powershell
cd agensi-mcp-server
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Optional for live Gmail API: place Desktop OAuth credentials.json and run:
python auth_bootstrap.py
```

### Verification & Test Coverage

- **Offline automated tests (`300 passed`):**
  - `python -m pytest agensi-skill/tests -q` → **178 passed**
  - `agensi-mcp-server/.venv/Scripts/python.exe -m pytest agensi-mcp-server/tests -q` → **122 passed** (includes real `MCPServer` `stdio` client/server roundtrip)
- **Live disposable-Gmail verification (via `agensi-mcp-server`):** Verified `format="metadata"` listing, zero `format="full"` calls on OTP/bank `BLOCK`, local body `ALLOW` on routine email, thread-bound draft creation, approval binding & edit invalidation, and one controlled synthetic self-send verified in Sent mail (`auto_send_enabled` remains `false`).

---

## License

MIT © 2025 [Arshad](https://github.com/syeedarshad)
---

<div align="center">

Built with Python · OpenRouter · Gmail API · Telegram Bot API · Streamlit · SQLite

</div>