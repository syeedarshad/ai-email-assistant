# Demo Script — AI Email Assistant (60–90 Seconds)

> [!NOTE]
> **Fictional Walkthrough Only**  
> This script demonstrates the skill's intended workflow using **fictional emails only**. It does **not** demonstrate actual email sending and does **not** claim that live Gmail integration has been tested.

---

## Scene 1: Setup & Capability Check (0:00 – 0:15)

- **On screen:** Agent chat with `AI Email Assistant` loaded and a simulated/test Gmail connector attached.
- **Narration / Captions:**  
  *"AI Email Assistant uses your agent's existing Gmail connector—no OAuth files, no external API keys, and no separate app setup. First, it inspects the connector's actual capabilities and confirms a narrow scope: unread emails from today."*

---

## Scene 2: Metadata-Only Privacy Screening (0:15 – 0:35)

- **On screen:** Four fictional unread emails appear by **sender and subject metadata only**:
  1. `noreply@auth.example.test` — `"Your OTP verification code"`
  2. `alerts@examplebank.test` — `"Your monthly account statement is ready"`
  3. `colleague@example.test` — `"Weekly project status update"`
  4. `recruiting@company.example.test` — `"Interview invitation — Software Engineer"`
- **Action shown:** `scripts/privacy_screen.py` runs locally on the metadata:
  - Email #1 → **`BLOCK` (`authentication_code`)** — body never requested.
  - Email #2 → **`BLOCK` (`financial`)** — body never requested.
  - Emails #3 & #4 → **`ALLOW_METADATA`** (heuristic pass only, not proof the body is safe).
- **Narration / Captions:**  
  *"OTP and banking emails are blocked from metadata alone before any body is fetched. For remaining messages, bodies are only retrieved if the connector has a trusted private pre-screen before the AI sees them—otherwise the assistant stays safely metadata-only."*

---

## Scene 3: Classification & Prioritization (0:35 – 0:55)

- **On screen:** Agent displays triage output for the allowed fictional items (assuming private pre-screen passed in this walkthrough):
  - **Email #3 (`Weekly project status update`):** `UPDATES` · Priority `4/10 (LOW)` · 3-bullet summary (key update, no action needed, no deadline).
  - **Email #4 (`Interview invitation — Software Engineer`):** `IMPORTANT` · Priority `9/10 (HIGH)` · 3-bullet summary + flagged: **Human decision required (interview/scheduling).**
- **Narration / Captions:**  
  *"Safe messages are summarized in three concise bullets and prioritized. Personal decisions like interviews and meetings are never auto-sent."*

---

## Scene 4: Approval-Bound Reply Preview (0:55 – 1:20)

- **On screen:** For Email #4, the agent displays:
  - Subject: `Interview invitation — Software Engineer`
  - Recipient & Thread ID
  - Reason approval is required: *Interview & scheduling decision*
  - Complete proposed reply text
  - Status banner: **`This message has not been sent.`**
  - Action options: **`Approve and send`** | **`Edit reply`** | **`Reject`** | **`Cancel/skip`**
- **Action shown:** User selects **`Edit reply`** to adjust the proposed time. The agent discards prior approval, displays the full revised reply, and asks for fresh explicit confirmation—nothing is sent.
- **Narration / Captions:**  
  *"Every approval is bound to the exact recipient, thread, and reply text. Editing invalidates prior approval, and nothing is ever sent without explicit confirmation and duplicate checks."*

---

## Copy-Pasteable Submission Form Demo (Fictional Request & Output)

> Use this block if the Agensi submission form asks for a text-based **Sample User Request** and **Sample Output** (fictional only; live Gmail integration is unverified).

**Fictional User Request:**
> Triage my unread emails from today using metadata only first. Block any sensitive emails, summarize safe items if supported, and draft a reply for any message that needs my decision without sending anything automatically.

**Fictional Assistant Output:**
```text
Capability Check:
- Gmail connector detected (fictional test session).
- Metadata-only listing: Available | Trusted private body pre-screen: Unavailable (staying metadata-only for body content unless noted).
- Automatic sending: Disabled for this session.

Metadata Privacy Screening Results (scripts/privacy_screen.py):
1. noreply@auth.example.test — "Your OTP verification code"
   -> BLOCK (authentication_code). Body not fetched. Open directly in Gmail.
2. alerts@examplebank.test — "Your monthly account statement is ready"
   -> BLOCK (financial). Body not fetched. Open directly in Gmail.
3. colleague@example.test — "Weekly project status update"
   -> ALLOW_METADATA (no known metadata indicator; body not certified safe).
   -> Metadata-only mode: Body not retrieved; full summary and auto-reply unavailable.
4. recruiting@company.example.test — "Interview invitation — Software Engineer"
   -> ALLOW_METADATA (human decision required: interview/scheduling).

Approval Required (Message #4):
- Subject: Interview invitation — Software Engineer
- Recipient: recruiting@company.example.test (Thread: thr_fictional_04)
- Why approval is required: Interview and scheduling decisions always require explicit human approval.
- Proposed Reply:
  "Hello, thank you for reaching out. Could you please share the available time slots for the interview? Best regards."
- Status: This message has not been sent.
- Actions: [Approve and send] [Edit reply] [Reject] [Cancel/skip]
```

