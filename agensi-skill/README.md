# Agensi AI Email Assistant Skill

This is an additional Agensi distribution package for the existing AI Email Assistant repository. The original Python app, Gmail OAuth integration, OpenRouter model usage, SQLite tracking, and Telegram approval flow remain separate and unchanged.

## Install and use

Load the package through Agensi in an agent that supports `SKILL.md`, then connect Gmail through that agent's normal connector consent flow. The skill does not grant Gmail access itself. Use a test account first. No separate Gmail API project, credentials file, Telegram bot, or AI-provider key is required by this package.

At runtime the agent must inspect connector capabilities. Mail reading may work without send permission; automatic or approved sending is only allowed when the connector reports authorized send capability, all documented safety gates pass, and (for automatic replies) the user has explicitly enabled automatic sending for the current session. If send is unavailable, use read-only triage or draft creation if available. Live connector behaviour has not been tested in this workspace.

## Package files

- `SKILL.md`: primary workflow and safety contract.
- `scripts/privacy_screen.py`: metadata-only deterministic pre-screen; no network or dependencies.
- `references/decision-policy.md`: approval and send guardrails.
- `references/compatibility-and-testing.md`: honest compatibility and test status.
- `DEVELOPMENT_PROGRESS.md`: ongoing implementation and handover record (project development copy; omit from buyer ZIP if desired).

## Privacy limitation

Sender/subject screening helps avoid fetching clearly sensitive messages, but cannot guarantee that an unflagged message body is safe. The skill retrieves bodies only when a connector can screen the complete content privately before model exposure. Ordinary connectors whose body results enter the model context remain metadata-only; in that mode, body summaries, content-based reply drafts, and automatic replies are unavailable, and you should use Gmail directly to read those messages. This conservative behavior avoids claiming privacy the agent connector cannot provide.

## Build

From the repository root, run:

```powershell
python -c "from zipfile import ZipFile, ZIP_DEFLATED; from pathlib import Path; root=Path('agensi-skill'); files=['SKILL.md','README.md','scripts/privacy_screen.py','references/decision-policy.md','references/compatibility-and-testing.md']; z=ZipFile(root/'dist/ai-email-assistant.zip','w',ZIP_DEFLATED); [z.write(root/f, f) for f in files]; z.close()"
```

The archive must place `SKILL.md` at its root and preserve the listed support paths. Keep project credentials, `.env`, OAuth files, databases, logs, and caches out of the archive. See `DEVELOPMENT_PROGRESS.md` for package validation and remaining external tests.
