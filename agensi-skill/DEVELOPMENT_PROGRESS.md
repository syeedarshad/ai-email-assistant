# Development Progress

Last updated: 2026-11-28

## Current status

Final release packaging complete (2026-11-30).
- **300 offline tests passed** (178 `agensi-skill` + 122 `agensi-mcp-server`).
- **Stage 3B live disposable-Gmail verification passed** via `agensi-mcp-server`
  (metadata-only retrieval, metadata-first `BLOCK` with zero `format="full"` calls,
  local body screening, live draft creation, approval binding & edit invalidation,
  and one controlled synthetic self-send verified in Sent).
- **Automatic sending remains disabled** (`auto_send_enabled=False`).
- `agensi-skill/dist/ai-email-assistant.zip` refreshed and validated (5 operational
  files, no credentials/tokens/cache). Ready for manual Agensi submission review
  with documented connector and external-laptop limitations.

---

## Completed — Phase 4 (Connector architecture investigation, 2026-11-28)

- Created `agensi-skill/PHASE_4_CONNECTOR_ARCHITECTURE_REPORT.md` (investigation
  only; no server built, no Gmail commands run, no paid Agensi tools invoked).
- Verified via live `find_tools` MCP calls and official Agensi docs that:
  - Agensi provides **zero** Gmail mailbox read/draft/send/pre-screen tools
    (`find_tools` returned only B2B lead-gen/email-verification tools).
  - Agensi skill ZIPs are strictly text-only (no `site-packages`,
    `node_modules`, virtual environments, or executables), so a custom MCP
    server cannot be bundled inside a marketplace skill ZIP.
- Compared 5 architectures (Antigravity `gmail` CLI, Agensi tools, custom
  Gmail API MCP server, private local screening + MCP interface, and other
  connectors like Zapier).
- Recommended **Custom Local Stdio MCP Server with built-in deterministic
  pre-screening** (companion repo) for protocol-level body privacy, with a
  metadata-only / stdlib CLI-wrapper fallback documented.
- Preserved all existing privacy, approval, and automatic-sending guardrails;
  kept `SKILL.md`, `README.md`, `dist/ai-email-assistant.zip`, and the
  standalone app untouched.

---

## Completed — Compatibility Investigation & Documentation (2026-11-28)

### Live Gmail plugin findings (disposable test account)

- **CLI initialization (`PASS`):** Official `gmail` CLI initialized with OAuth2
  scopes `gmail.modify`, `gmail.compose`, `gmail.send`, and `userinfo.email` on
  a separate disposable test account (personal Gmail was never accessed).
- **JSON search (`gmail readonly search ... --json`):** Returned only `id` and
  `threadId` (`CANARY_DETECTED: False`, no raw output exposed). Missing `sender`,
  `subject`, `date`, and `labels`.
- **Plain-text search (`gmail readonly search`):** Detected `message ID`,
  `sender`, and `date` (`CANARY_DETECTED: False`, no raw output exposed), while
  `threadId`, `subject`, and `labels` were not detected.
- **Metadata-only compatibility (`BLOCKED`):** Neither search output provides the
  complete metadata set (`id`, `threadId`, `sender`, `subject`, `date`,
  `labels`) needed by `scripts/privacy_screen.py` (missing `subject` fails
  closed to `REVIEW`).
- **Pre-model body screening (`FAIL` — Connector Limitation):** Stock `gmail`
  CLI body commands (`readonly read`, `get`, `get-thread`) write raw bodies
  directly to stdout (entering model context) without a private pre-screen gate.
- **Draft, send, approval, edit, duplicate-send, and timeout (`NOT TESTED` /
  `BLOCKED`):** Halted safely before any body retrieval or mutation; no emails
  were drafted, sent, modified, or deleted.

### Documentation updates (2026-11-28)

- Updated `agensi-skill/references/compatibility-and-testing.md` with verified
  `PASS` / `FAIL` / `BLOCKED` / `NOT TESTED` status for the Antigravity `gmail`
  plugin CLI and the requirements for a compatible connector.
- Updated `agensi-skill/DEVELOPMENT_PROGRESS.md` with complete compatibility
  findings and connector-independent next steps.
- Kept `SKILL.md`, `README.md`, and `dist/ai-email-assistant.zip` unchanged.

---

## Completed — Phase 6 (Marketplace submission preparation, 2026-11-26)

- Created `agensi-skill/MARKETPLACE_LISTING.md` (product details, features,
  use cases, requirements, privacy explanation, limitations, 6-question FAQ,
  and free-vs-paid pricing proposal).
- Created `agensi-skill/INSTALLATION_GUIDE.md` (step-by-step first-time buyer
  guide starting with a disposable test account and metadata-only mode).
- Created `agensi-skill/DEMO_SCRIPT.md` (60–90 second fictional walkthrough of
  classification, prioritization, sensitive blocking, and approval binding).
- Maintained honest accuracy boundaries: no live Gmail claims, no universal
  agent compatibility claims, no invented testimonials or platform pricing rules.
- Operational buyer ZIP (`agensi-skill/dist/ai-email-assistant.zip`) kept
  unchanged (5 operational files, 13,630 bytes).

---

## Completed — Phase 5 (Compatibility testing preparation, 2026-11-26)

- Created `agensi-skill/COMPATIBILITY_TEST_PLAN.md` with:
  - Status definitions (`PASS`, `FAIL`, `BLOCKED / NOT TESTED`).
  - Required connector capability discovery checklist (5 core capabilities).
  - 10-point manual compatibility testing checklist.
  - 9 fictional test cases (`TC-01` through `TC-09`) using synthetic `@example.test`
    data and documented expected outcomes.
  - Fillable live compatibility test report template for a disposable test
    Gmail account and buyer-equivalent agent environment.
- Operational buyer ZIP (`agensi-skill/dist/ai-email-assistant.zip`) kept
  unchanged (5 operational files, 13,630 bytes).

---

## Completed — Phase 1 (initial skill build, 2026-11-26)

- Inspected existing classifier, sensitive detector, decision detector, priority
  analyzer, summarizer, and reply generator.
- Created a separate Agensi skill directory and root-level skill definition with
  required frontmatter.
- Added privacy metadata screen, human-approval policy, capability discovery,
  fail-safe behavior, duplicate checks, README, and test-status reference.
- Reviewed current Agensi packaging docs: root SKILL.md/frontmatter, text-only
  package inputs, 50 MB website ZIP limit, and scripts execute as shipped.
- Built `agensi-skill/dist/ai-email-assistant.zip` with root-level `SKILL.md`
  and the required support paths.
- Investigated the current agent's available app integrations: no callable Gmail
  tools are exposed. An optional Gmail connection was declined, so it is not
  connected or authenticated; no schemas are available to inspect.
- Documented this environment's exact integration blocker and the safe
  verification path in `references/compatibility-and-testing.md`.
- Preserved original standalone application code and dependencies.

---

## Completed — Phase 2 (privacy screening and test expansion, 2026-11-26)

### privacy_screen.py changes

Rewrote detection rules from 7 flat patterns to 6 ordered rule groups.
Rule ordering is now explicit and documented in-source:

  authentication_code → security_alert → identity → password_account
  → financial → legal_or_confidential

This ordering prevents a sender domain containing "bank" from shadowing a more
specific category (identity, security) that should fire first.

**New or expanded patterns per category:**

| Category | Added coverage |
|---|---|
| `authentication_code` | `authenticator code`, `sign-in code`, `login code`, `access code`, `security code`, `your code is`, `enter...code`, `2FA`, `MFA`, `two-factor`, `two-step`, `2-step verification` |
| `security_alert` | `security notice`, `security warning`, `suspicious login/activity/access`, `new login/device/location detected`, `unauthorized access/sign-in`, `account locked/suspended/compromised/disabled/blocked`, `failed login/sign-in`, `multiple failed/unsuccessful login`, `unrecognized device/location`, `fraud alert/detected`, `device not recognized`, `location not recognized` |
| `identity` | `Aadhaar`/`Aadhar` standalone, `PAN card`, `PAN number`, `driving licence`/`driver's license`, `national ID`, `national identity`, `social security number/card`, `SSN`, `birth certificate`, `voter ID`, `voter card`, `tax documents` (plural), `ID proof`, `ID verification` |
| `password_account` | `password has expired/expiring`, `create a new password`, `activate your account`, `reactivate your account`, `account has been locked — unlock it here` (long-range match), `forgot password`, `forgotten password`. Rewrote patterns to avoid trailing `\b` breaking `expir*` root matches. |
| `financial` | `transaction notification/receipt/detail/statement/history`, `payment receipt/confirmation/failed/declined/overdue/reminder/processed/successful`, `pay slip`, `pay stub`, `bank statement`, `account statement`, `wire transfer`, `EMI`, `loan due/overdue/payment/reminder`, `refund processed/issued/initiated`, `auto-debit`, `standing order`, `direct debit`, `NEFT`/`RTGS`/`IMPS`/`UPI` paired transfers, `statement of account`, `financial statement` |
| `legal_or_confidential` | `legal action/warning/demand/letter`, `court summons/notice/filing`, `cease and desist`, `demand letter`, `notice of claim/default/termination`, `arbitration notice/demand/proceeding`, `strictly confidential`, `privileged and confidential/communication/document`, `NDA`, `non-disclosure`, `without prejudice` |

Patterns compile once at import time. No network, no third-party packages.
`ALLOW_METADATA` wording explicitly states the result is not proof that the body
is safe (preserved from Phase 1).

### test_privacy_screen.py changes

Expanded from 6 tests to 178 parametrized tests across 7 test classes / functions.

| Test area | Tests |
|---|---|
| Output schema | 4 |
| OTP / authentication codes (parametrized) | 18 |
| Password reset / account recovery (parametrized) | 17 |
| Financial indicators (parametrized) | 28 |
| Identity / KYC (parametrized) | 21 |
| Security alerts (parametrized) | 25 |
| Legal / confidential (parametrized) | 23 |
| Case-insensitive matching | 6 |
| Missing / empty / None / wrong-type metadata | 13 |
| CLI malformed / non-object JSON / empty input | 8 |
| False-positive / allow cases | 15 |
| **Total** | **178** |

False-positive tests confirmed not blocked: promotional discount codes, zip codes,
promo codes, QR codes, "payment options" newsletters, "statement of work",
"receipt of your application", "passport to adventure" travel copy, ordinary
project/meeting/job-offer/newsletter emails, "code review" notifications, and
"your profile is now verified" social notifications.

---

## Completed — Phase 3 (SKILL.md hardening and documentation alignment, 2026-11-26)

### SKILL.md changes

- Bumped frontmatter version from `0.1.0` to `0.1.1`.
- **Capability discovery:** Explicit requirement to inspect runtime-exposed
  connector schemas only, report available/absent/unknown capabilities, stop if
  Gmail is absent, and never invent tool names, parameters, scopes, or return
  semantics from assumptions or other products.
- **Privacy before model exposure:** Explicitly prohibited sending OTP, banking,
  authentication, financial, identity, security, or legal/confidential content
  to an external AI model. Clarified that snippets entering model context carry
  the same privacy risk as full bodies, and added the exact user-facing
  disclosure when no private pre-screen path is available (body summaries,
  content-based reply drafts, and automatic replies are unavailable).
- **Controlled automatic sending:** Preserved intentional automatic sending
  with 9 explicit affirmative conditions (explicit session-level opt-in, privacy
  gate + private pre-screen, complete message, routine/factual, accurate with
  no invented content, verified send permission, exact recipient/thread/reply,
  duplicate check passed, verifiable send result). Clarified that single-message
  opt-in does not carry forward and missing/uncertain conditions fall through to
  draft + human approval.
- **Human approval and approval binding:** Bound approval strictly to 5 items
  (source message ID, thread ID, exact recipient, exact reply text, current
  approval action). Clarified voiding on edit, session interruption/restart, or
  expiry; expanded ambiguous non-approval examples (`"looks good"`, `"fine"`,
  `"okay"`, `"yes"`, `"sure"`, `"go ahead"` unless unambiguously bound); and
  prohibited shared approvals across simultaneous requests.
- **Duplicate-send prevention:** Required both Thread/Sent check and
  conversation action record check before sending, immediate recording of
  send attempts, and strict no-blind-retry on timeout or uncertain outcome.

### Documentation alignment

- `agensi-skill/README.md`: Aligned install/use and privacy limitation text
  with `SKILL.md` (explicit session opt-in for automatic sending, unavailable
  body summaries/replies/auto-replies in metadata-only mode, untested live
  connector behaviour).
- `agensi-skill/references/decision-policy.md`: Aligned routine candidates
  section to reference all 9 automatic-sending conditions in `SKILL.md`.
- `agensi-skill/references/compatibility-and-testing.md`: Updated verification
  status from 6 checks to 178 offline checks and noted Phase 3 hardening.

---

## Files created — Phase 1

- `agensi-skill/SKILL.md`
- `agensi-skill/README.md`
- `agensi-skill/DEVELOPMENT_PROGRESS.md`
- `agensi-skill/scripts/privacy_screen.py`
- `agensi-skill/references/decision-policy.md`
- `agensi-skill/references/compatibility-and-testing.md`

## Files modified — Phase 2

- `agensi-skill/scripts/privacy_screen.py` — expanded rules and rule ordering
- `agensi-skill/tests/test_privacy_screen.py` — 6 → 178 tests
- `agensi-skill/dist/ai-email-assistant.zip` — rebuilt (privacy_screen.py changed)

## Files modified — Phase 3

- `agensi-skill/SKILL.md` — hardened privacy, auto-send, approval, duplicate, and capability rules
- `agensi-skill/README.md` — aligned metadata-only and auto-send disclosures
- `agensi-skill/references/decision-policy.md` — cross-referenced 9 auto-send conditions
- `agensi-skill/references/compatibility-and-testing.md` — updated test count (178) and Phase 3 status
- `agensi-skill/dist/ai-email-assistant.zip` — rebuilt (operational files changed)
- `agensi-skill/DEVELOPMENT_PROGRESS.md` — updated with Phase 3 record

## Files not modified

- None outside the `agensi-skill/` directory.
- Original standalone application, `.env`, OAuth files, and databases are untouched.

---

## Tests executed

### Phase 1 baseline

- `python -m pytest agensi-skill\tests -q` — 4 passed (2026-11-26).
- `python -m pytest agensi-skill\tests -q` — 6 passed (2026-11-26).
- Rerun — 6 passed (2026-11-26).

### Phase 2

- First run after expanding rules and tests — **161 passed, 17 failed** (rule
  ordering and missing patterns identified).
- Second run after rule-ordering fix and pattern additions — **175 passed, 3 failed**
  (password-expiry boundary, account-unlock long-range, and tax-documents plural).
- Third run after targeted fixes — **178 passed, 0 failed** (2026-11-26).

### Phase 3

- `python -m pytest .\agensi-skill\tests -q -v` — **178 passed, 0 failed, 0 skipped** (2026-11-26, 0.93s).

### Warning (non-fatal, all phases)

`pytest-asyncio` deprecation: `asyncio_default_fixture_loop_scope` unset.
Unrelated to these tests (all synchronous).

---

## ZIP status — Phase 3

Rebuilt after Phase 3 operational documentation changes.

| Item | Result |
|---|---|
| Path | `agensi-skill/dist/ai-email-assistant.zip` |
| Size | 13,630 bytes (13.31 KB) |
| Below 50 MB Agensi limit | Yes |
| `SKILL.md` at archive root | Yes |
| File count | 5 |
| Cache or compiled files | None |
| Credential / token / OAuth files | None |

Archive contents: `SKILL.md`, `README.md`, `scripts/privacy_screen.py`,
`references/decision-policy.md`, `references/compatibility-and-testing.md`.

`DEVELOPMENT_PROGRESS.md` and `tests/` are excluded from the buyer archive.

---

## Known issues and limitations

- Metadata heuristics cannot guarantee body privacy. The skill forbids full-body
  retrieval unless a connector can route content through private pre-screening
  before model exposure; ordinary connectors remain metadata-only until verified.
- No Gmail connector is installed/connected in this session, so tool names,
  metadata/body separation, thread/send semantics, confirmation, and draft behavior
  are not verified.
- Approval ambiguity, send permission failure, and duplicate-send scenarios cannot
  be exercised until callable Gmail operations and a separate test account are
  available.
- Heuristic rules cover common English-language patterns. Non-English OTP phrasing
  and regional identity-document keywords outside the current list are not covered.
- No external laptop test or separate test Gmail account has been used.
- Agensi listing/creator submission not performed.
- `agensi-skill/` is currently untracked in Git (not committed or pushed).

---

## Pending tasks

1. In a buyer's compatible AI-agent environment that already has Gmail available,
   use a separate test account and inspect actual tool schemas and permission scopes.
2. Verify metadata-only listing and determine whether full bodies enter model context
   before any private screening. If they do, preserve metadata-only behavior.
3. With disposable messages, test read/thread lookup, draft, send authorization,
   send confirmation, permission failure, ambiguous approval, edit requiring new
   approval, and duplicate prevention.
4. Test conversational approval and edited-reply reapproval in a live compatible
   agent.
5. Run external laptop installation and update test status.
6. Commit `agensi-skill/` to Git after agreeing on what to include.
7. Prepare marketplace listing copy after product and tests are validated. Do not
   submit or publish without explicit permission.

---

## Next recommended task

**Live connector schema inspection** — in a buyer-equivalent Agensi-compatible
agent that exposes a Gmail connector, with a separate disposable test account:

1. Confirm whether the metadata-listing tool can return sender/subject/date/labels
   without returning body or snippet to model context.
2. If body retrieval is a separate call, determine whether the tool response enters
   model context directly (ordinary connector) or passes through a private
   pre-screen path.
3. Document the connector's reported permission scopes including send.
4. Test a send call and observe the success, failure, and timeout responses.

Until that environment is available, no Gmail operation can safely be implemented
or claimed as tested here.

---

## Current working state

Phase 3 complete locally:
- `SKILL.md`, `README.md`, and reference docs hardened and aligned.
- 178 offline privacy-screening tests pass.
- ZIP rebuilt and validated (13,630 bytes, 5 files, clean).
- Connector operations and end-to-end sending remain policy-defined and unverified
  in a live Gmail agent.
- Not release-ready.

---

## Release principle

"I would rather spend one extra day making sure automatic sending and privacy
protections work than release a skill that could mishandle someone's emails."
