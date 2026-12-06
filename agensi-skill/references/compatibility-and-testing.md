# Compatibility and test record

## Connector requirements

This skill is connector-agnostic because agent Gmail integrations expose different tools and scopes. At runtime, discover the actual operations and permissions for metadata listing, message/thread reading, draft creation, sending, and sent-message verification.

## Investigation 1 — Development environment without Gmail (2026-11-26)

- No Gmail read, search, thread, draft, send, or sent-verification tool was callable in the initial session.
- Metadata/body separation, body visibility, private pre-screening, Gmail scopes, conversational approval, permission failures, duplicate handling, and send confirmation were all `NOT TESTED`.

## Investigation 2 — Antigravity Official Gmail Plugin CLI (2026-11-28, Disposable Test Account)

Tested against `antigravity-plugins-official/plugin/gmail` (v0.0.7, Go CLI `gmail`) using a separate disposable test Gmail account (personal Gmail was never accessed; no emails were drafted, sent, modified, or deleted).

### Observed capabilities & limitations

- **CLI initialization (`PASS`):** `gmail` CLI initialized and authenticated on the disposable account with scopes `gmail.modify`, `gmail.compose`, `gmail.send`, and `userinfo.email`.
- **Metadata-only listing (`BLOCKED`):**
  - `gmail readonly search ... --json` returned only `id` and `threadId` (`sender`, `subject`, `date`, and `labels` were absent).
  - Plain-text `gmail readonly search` showed `message ID`, `sender`, and `date`, while `threadId`, `subject`, and `labels` were not detected.
  - Because `scripts/privacy_screen.py` requires both `sender` and `subject` (missing `subject` fails closed to `REVIEW`), complete metadata-first compatibility is **BLOCKED** on the stock `gmail` CLI.
- **No canary/body leakage in `readonly search` (`PASS` scoped to Email A):** Neither `--json` nor plain-text `readonly search` exposed the fictional canary marker (`CANARY_BODY_DO_NOT_EXPOSE_`) or fictional body text for Email A. *(Note: absence of a canary in one scoped search does not prove general body/snippet safety.)*
- **Pre-model body screening (`FAIL` — Connector Architecture Limitation):** `gmail readonly read`, `gmail readonly get`, and `gmail readonly get-thread` output raw message bodies directly to stdout (entering AI model context immediately) with no pre-model private screening step. Pre-model body screening is **unsupported** by the stock `gmail` CLI.
- **Draft, send, approval, edit, duplicate-send, and timeout checks (`NOT TESTED` / `BLOCKED`):** Halted before body/send testing due to the metadata-first blocker and strict safety rules.

### What a compatible connector must provide

1. Metadata-only listing/search returning all required fields (`id`, `threadId`, `sender`, `subject`, `date`, `labels`) without snippets, body text, or attachments.
2. A trusted private pre-screen boundary before body text enters AI model context (otherwise the connector must remain strictly metadata-only).
3. Thread-aware draft/send and Sent/thread verification primitives.

## Current verification status

- Package policy and file layout: authored for Agensi's published `SKILL.md` and ZIP rules; hardened in Phase 3 for privacy gating, controlled automatic sending, approval binding, and duplicate-send prevention.
- Privacy metadata script: **PASS** — 178 focused offline checks pass (expanded in Phase 2); details are recorded in `DEVELOPMENT_PROGRESS.md`.
- Companion privacy-gated local `stdio` MCP server (`agensi-mcp-server`):
  - Offline & real `stdio` MCP tests: **PASS** — 122 offline tests pass.
  - Disposable Gmail account live verification (Stage 3B, 2026-11-30):
    - Live metadata-only retrieval (`format="metadata"`): **PASS**
    - Live body privacy gating (OTP & bank `BLOCK` with zero `format="full"` calls; routine `ALLOW` after local screening): **PASS**
    - Live draft creation & thread/header verification: **PASS**
    - Approval binding & edit invalidation over real `stdio` MCP: **PASS**
    - Single controlled synthetic self-send & Sent-folder verification: **PASS**
    - Duplicate-send prevention (guarded check) & simulated timeout no-retry: **PASS**
    - Automatic sending: **Disabled (`auto_send_enabled=False`) / NOT TESTED**
- Antigravity official `gmail` plugin CLI (`v0.0.7`):
  - CLI initialization & scope discovery: **PASS**
  - Metadata-only compatibility (`sender` + `subject` + `threadId` + `date` + `labels`): **BLOCKED**
  - Pre-model body screening: **FAIL** (unsupported by stock `gmail` CLI)
- External laptop installation: **NOT TESTED**
- Marketplace submission or publication: **NOT PERFORMED** (prepared for manual review/submission).

Do not describe any untested or blocked item as compatible or verified. Update this file after testing a compatible connector or private pre-screen wrapper.
