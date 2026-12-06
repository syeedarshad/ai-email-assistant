# Phase 4: Agensi Gmail Connector Architecture Investigation Report

**Project:** AI Email Assistant Agensi Skill (`D:\ai-email-assistant\agensi-skill`)  
**Repository:** `https://github.com/syeedarshad/ai-email-assistant`  
**Date:** 2026-11-28  
**Phase Type:** Investigation & Documentation Only (No code changes, no Gmail commands, no paid tools)

---

## 1. Executive Summary

Our Phase 3 live compatibility test against the official Antigravity Gmail plugin (`antigravity-plugins-official/plugin/gmail` v0.0.7, Go CLI `gmail`) confirmed two critical blockers:
1. `gmail readonly search` does not return the complete metadata set (`id`, `threadId`, `sender`, `subject`, `date`, `labels`) required by `scripts/privacy_screen.py` (missing `subject` fails closed to `REVIEW`).
2. `gmail readonly read`, `get`, and `get-thread` output raw email bodies directly to stdout (entering the AI model context) with no pre-model private screening boundary.

Investigating Agensi's official documentation and live tool catalogue (`find_tools`) confirmed that **Agensi provides zero Gmail mailbox tools**, and **Agensi marketplace skill ZIPs are text-only** (no bundled `site-packages`, `node_modules`, virtual environments, or executables), meaning a custom MCP server cannot be bundled inside an Agensi skill ZIP for zero-setup distribution.

**Conclusion:**
- **For strict protocol-level privacy enforcement:** The strongest architecture is a **Custom Local Stdio MCP Server (Python) with built-in private pre-screening** (distributed as a companion repo alongside the skill, since Agensi ZIPs cannot bundle dependencies or background servers).
- **For pure Agensi Marketplace ZIP distribution without buyer OAuth setup:** The only Agensi-packable fallback is keeping `SKILL.md` **strictly metadata-only** for connectors that support full metadata headers, or adding a **zero-dependency Python stdlib pre-screen wrapper** for CLI connectors (noting this relies on agent prompt compliance rather than protocol-level enforcement and remains untested).
- **Go / No-Go:** **NO-GO** for public Agensi marketplace release until a compatible metadata-first connector or private screening boundary is implemented and verified end-to-end on a disposable test account.

---

## 2. Official Agensi Capabilities Verified

Verified from official Agensi documentation (`https://www.agensi.io/docs`, `https://www.agensi.io/docs/packaging`, `https://www.agensi.io/mcp`, `https://www.agensi.io/tools`) and live read-only `agensi` MCP tool queries (`find_tools`, `list_categories`, and tool schemas):

| Capability Question | Verified Finding | Source / Evidence |
|---|---|---|
| **Does Agensi support custom MCP servers?** | **Yes (at the client/agent level, not inside skill ZIPs).** Agents like Antigravity, Cursor, Claude Code, and Codex can run local `stdio` MCP servers configured in `mcp_config.json` alongside Agensi's remote HTTP MCP (`https://mcp.agensi.io/mcp/auth`). | `agensi.io/docs`, `agy-customizations/docs/mcp_servers.md` |
| **Can a skill invoke custom tools or local services?** | **Yes, with strict packaging limits.** Skills can include text-based scripts under `scripts/` (ideally Python stdlib only, < 20 KB per script). Agensi also lets creators attach up to 10 Agensi platform tools via `set_skill_tools`. | `agensi.io/docs/packaging`, `set_skill_tools` schema |
| **Can private/local MCP servers be used alongside Agensi?** | **Yes.** Local `stdio` MCP servers run on the user's machine independently of Agensi's remote MCP server. | `agensi.io/docs`, `mcp_servers.md` |
| **Do Agensi tools expose Gmail mailbox / metadata-only retrieval?** | **No.** `find_tools(query="gmail")` returned 1 lead-enrichment tool (`leadmagic.x.personal-email-finder`, \$0.065/call). `find_tools(query="email")` returned 259 B2B lead-gen/verification tools. **Zero Gmail inbox/read/draft/send tools exist on Agensi.** | Live `find_tools` MCP call (2026-11-28) |
| **Can an Agensi platform tool screen email bodies privately before model exposure?** | **No.** No Gmail mailbox or private email-screening tool exists in Agensi's tool catalogue. | Live `find_tools` MCP call |
| **Are thread-aware draft, send, and Sent-folder verification supported by Agensi tools?** | **No.** Agensi provides no email-sending or mailbox-reading tools; those must come from the buyer's agent connector or a custom MCP server. | Live `find_tools` MCP call |
| **Deployment & packaging restrictions** | Website ZIP limit: 50 MB, 1,000 files, `SKILL.md` at root. **Strictly text-only:** executables (`.exe`, `.dll`, `.bin`, etc.), `node_modules`, `site-packages`, and virtual environments are blocked or stripped. | `agensi.io/docs/packaging`, `submit_skill` schema |

---

## 3. Gmail Connector Comparison (Architectures A–E)

| Criteria | A. Official Antigravity `gmail` Plugin CLI (`v0.0.7`) | B. Agensi-Provided Gmail Tools | C. Custom Local MCP Server (Gmail API) | D. Private Local Screening Service + MCP Interface | E. Other Connectors (e.g., Zapier Plugin / 3rd-Party MCP) |
|---|---|---|---|---|---|
| **Metadata-only access** | **BLOCKED** (`--json` has only `id`, `threadId`; plain text lacked `subject`, `labels`) | **N/A** (Does not exist) | **YES** (Gmail API `format="metadata"`, `metadataHeaders=["From","Subject","Date"]`) | **YES** (Enforced inside local service before returning to MCP client) | **UNKNOWN** (Untested; Zapier/3rd-party tools often return snippets/bodies) |
| **Private pre-model body screening** | **NO** (`read`/`get` dump raw bodies to stdout / model context) | **N/A** | **Partial** (Only if screening is built into the MCP tool, which is Option D) | **YES** (Deterministic screening runs locally before any text reaches the model) | **NO / UNKNOWN** (Most third-party connectors return body/snippet directly to model) |
| **Gmail auth & permissions** | Built-in Antigravity OAuth (`gmail.modify`, `compose`, `send`) | **N/A** | Buyer must create Google Cloud OAuth credentials (`credentials.json`) | Buyer needs Google Cloud OAuth **or** service wraps an already-authenticated local CLI | OAuth via Zapier / third-party platform |
| **Draft & Send support** | Yes (`mutate create-draft`, `mutate reply`, `send`) — untested | **N/A** | Yes (full Gmail API `drafts.create`, `messages.send` with `threadId`) | Yes (exposed as gated MCP tools) | Varies by connector |
| **Thread ID & Message ID handling** | Partial (`--json` search has `id` + `threadId`; plain text missed `threadId`) | **N/A** | Full (exact `id` and `threadId` from Gmail API) | Full | Varies |
| **Sent-folder verification** | Documented (`readonly search "in:sent ..."`) — untested | **N/A** | Full (`q="in:sent"`, `threads.get`) | Full | Varies |
| **Deployment complexity** | Low (1-click plugin install) | **N/A** | High for non-technical buyers (OAuth setup + `mcp_config.json`) | Medium–High (requires local Python MCP setup or companion installer) | Low–Medium (external account required) |
| **Security risks** | High for body leakage if `read`/`get` is called; missing `subject` blocks triage | **N/A** | Low if local; risk of raw body exposure if server exposes unscreened `get_body` | **Lowest** — protocol-level isolation prevents unscreened body from ever reaching LLM | Medium–High (external SaaS hop + potential body exposure to LLM) |
| **Agensi Marketplace ZIP compatible?** | Yes (instructions only), **but blocked by missing metadata & body exposure** | **No** (no tools exist) | **No** (cannot bundle `google-api-python-client` / `mcp` / OAuth in skill ZIP) | **No** for standalone MCP server; **Yes** only if packaged as a zero-dep Python stdlib script wrapping an existing CLI | Yes (instructions only), unverified |

---

## 4. Privacy Architecture Analysis

All 10 mandatory privacy and safety rules from `SKILL.md` and `references/decision-policy.md` remain **non-negotiable**:
- OTP, authentication, banking, financial, password reset, security alert, KYC/identity, and legal/confidential emails must **never** be sent to an external AI model.
- Email bodies must **never** enter model context before trusted private screening.
- When safe body screening is impossible, the skill must stay **metadata-only** and direct the user to Gmail.
- Automatic sending retains explicit session-level opt-in and all 9 documented conditions; interviews, meetings, scheduling, commitments, and ambiguous decisions always require 5-field-bound human approval; edits void prior approval; uncertain sends are never retried blindly.

**Why protocol-level isolation matters:**
In a standard CLI or connector where `read_email` returns raw body text directly to the AI agent, privacy depends purely on the LLM *choosing not to call* `read_email`. If the LLM calls it once, body text enters model context immediately and cannot be un-exposed. A **private pre-screen boundary** (Option D) solves this structurally by ensuring the tool itself screens the message locally in Python *before* returning any output to the model.

---

## 5. Recommended Architecture

### Primary Recommendation: **Option D — Private Local Pre-Screening MCP Server (Stdio) on Windows**
- **How it works:** A lightweight local Python `stdio` MCP server runs on the buyer's Windows machine (`mcp_config.json`) and exposes **only privacy-gated tools** to the AI agent:
  1. `list_screened_metadata(query, max_results)` — fetches `id`, `threadId`, `From`, `Subject`, `Date`, `labelIds` (via Gmail API `format="metadata"`), runs `privacy_screen.py` locally, and returns `BLOCK` / `REVIEW` / `ALLOW_METADATA` per message with **zero** snippets or bodies.
  2. `read_screened_body(message_id)` — fetches the body **inside the local Python process**, runs both metadata screening and deterministic full-body sensitive-content screening (reusing our standalone app's `sensitive_detector` logic locally without any LLM call), and **refuses** to return body text if any sensitive pattern matches.
  3. `create_draft(...)`, `send_reply(...)`, and `verify_sent(...)` — enforce thread IDs and Sent-folder duplicate checks at the tool boundary.
- **Why it is preferable:**
  - Enforces pre-model privacy **structurally at the MCP protocol boundary** (the LLM literally has no tool that returns unscreened email bodies).
  - Runs 100% locally on Windows; **no separate cloud server or hosting is required**.
  - Works across Antigravity, Cursor, Claude Code, and Codex.
- **Marketplace distribution reality (CRITICAL):**
  - Because Agensi skill ZIPs **cannot** bundle Python dependencies (`mcp`, `google-api-python-client`, `google-auth`) or automatically register local MCP servers, this MCP server **cannot** be distributed as a self-contained Agensi marketplace ZIP.
  - Instead, it must be distributed as an **open-source companion MCP server** (e.g., in the GitHub repository) that users install/configure locally, paired with the Agensi `SKILL.md` package.
- **Estimated implementation difficulty:** **Medium** (standard Python `mcp` SDK + Gmail API `format="metadata"` + deterministic body screening + Windows `stdio` testing on the disposable account).

### Fallback Architecture (If Zero-Setup Agensi ZIP Distribution Is Mandatory):
- Keep `agensi-skill` as a **connector-agnostic `SKILL.md` skill** with **no custom MCP server**:
  - **Option F1 (Metadata-Only + Compatible Connector):** Target only connectors that prove full 6-field metadata-only listing (`id`, `threadId`, `sender`, `subject`, `date`, `labels`) and stay strictly **metadata-only** when no trusted pre-screen exists.
  - **Option F2 (Stdlib CLI Wrapper — Antigravity `gmail` plugin only):** A zero-dependency Python stdlib script inside `agensi-skill/scripts/` that invokes `gmail readonly get <id>` via `subprocess` (`capture_output=True`), screens headers + body *inside Python*, and prints only safe metadata or screened non-sensitive text to stdout. *(Caveat: relies on agent prompt compliance not to call `gmail readonly read` directly, and `gmail readonly get` output structure is untested.)*

---

## 6. Required Components & Dependencies (Primary Architecture — Option D)

- **Runtime:** Python 3.11+ on Windows (already 3.13.13 in workspace).
- **Python packages (for companion MCP server only — NOT inside Agensi ZIP):**
  - `mcp` (official Python MCP SDK, `stdio` transport)
  - `google-api-python-client`, `google-auth-oauthlib`, `google-auth-httplib2`
- **Local screening logic:** Reuse `agensi-skill/scripts/privacy_screen.py` + deterministic body screening rules (no LLM calls inside the screener).
- **Hosting:** None required (runs locally via `stdio` subprocess spawned by Antigravity).

---

## 7. Estimated Implementation Stages

1. **Stage 1 — Design & Prototype Local MCP Server (Disposable Account):** Build a minimal local `stdio` MCP server exposing `list_metadata`, `read_screened_body`, `create_draft`, `send_reply`, and `check_sent`.
2. **Stage 2 — Deterministic Body Screener:** Add offline unit tests covering OTP, banking, password reset, KYC, and legal indicators inside email bodies (never returning raw sensitive bodies).
3. **Stage 3 — Live Compatibility Testing (`COMPATIBILITY_TEST_PLAN.md`):** Run `TC-01` through `TC-09` on the disposable test Gmail account (verifying metadata-only isolation, body blocking, approval binding, edit invalidation, timeout no-retry, and duplicate prevention).
4. **Stage 4 — Documentation & Distribution Alignment:** Update `SKILL.md`, `README.md`, `MARKETPLACE_LISTING.md`, and `compatibility-and-testing.md` to match the verified connector setup accurately.

---

## 8. Risks & Unresolved Questions

- **Agensi Distribution vs. Turnkey UX:** Requiring buyers to install a companion Python MCP server and Google Cloud OAuth credentials adds friction compared to a 1-click Agensi skill. (Alternatively, if Antigravity's `gmail` plugin CLI is updated to support `--format=metadata` or if a zero-dep stdlib wrapper over `gmail readonly get` is verified safe, friction drops significantly.)
- **`gmail readonly get` behaviour is untested:** We have not inspected `gmail readonly get <id>` output (intentionally avoided reading bodies in Phase 2–3).
- **Other agents' Gmail connectors:** Whether Cursor/Claude/Codex Gmail connectors expose full metadata without bodies is **unknown**.

---

## 9. Go / No-Go Recommendation

- **Public Agensi Marketplace Release:** **NO-GO** (cannot release until a connector passes `COMPATIBILITY_TEST_PLAN.md` end-to-end).
- **Proceeding to Architecture Implementation (Next Phase):** **GO** — specifically, decide between:
  1. Building the **companion local Python `stdio` MCP server** (highest privacy assurance, protocol-level isolation), **or**
  2. Prototyping a **zero-dependency Python stdlib wrapper** around the already-authenticated Antigravity `gmail` CLI (lowest friction, Antigravity-specific, prompt-compliance boundary).
