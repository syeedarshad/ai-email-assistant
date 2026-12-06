# Decision and sending guardrails

The existing standalone app separates sensitive screening, decision detection, priority analysis, classification, summarization, and reply generation. This skill carries those workflow concepts forward without importing the standalone app's OpenRouter, Gmail OAuth, SQLite, or Telegram dependencies.

## Always require approval

- Job interviews, hiring decisions, offers, or employment commitments.
- Meetings, calls, appointments, invitations, or scheduling, especially dates/times.
- Questions about availability, preferences, opinions, agreement, approval, or consent.
- Promises, deadlines, deliverables, pricing, negotiation, legal/financial matters, or personal commitments.
- Requests whose intent or required facts are unclear.

## Routine candidates

Only an explicit user-enabled automation policy in the current session/workflow can permit automatic sends. Potential candidates include a simple acknowledgement or a response containing already verified, non-sensitive, generic information. A candidate still requires all nine automatic-sending conditions in `SKILL.md` to be affirmatively satisfied (including the confirmed private pre-screen path, verified send permission, duplicate check, and verifiable send result); this list grants no permission by itself.

## Sensitive screening

The metadata script runs before full-body retrieval. It blocks known sensitive sender/subject indicators and routes incomplete metadata to review. An `ALLOW_METADATA` result means only that no configured indicator matched metadata. It does not certify the body as safe. If full content cannot be screened before model exposure, the skill must disclose this limit and must not claim complete sensitive-email privacy.

## Duplicate and uncertain outcomes

Use both Gmail thread/Sent checks and current conversation state. Gmail send operations may not be idempotent. A timeout after a send is an unknown result, not a failed send: verify before taking any further action. If verification cannot be performed, do not retry.
