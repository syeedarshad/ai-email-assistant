"""One-time desktop OAuth bootstrap helper for the disposable Gmail test account.

Uses Google's official InstalledAppFlow with ONLY the configured disposable
account credentials and the three minimal scopes defined in gmail_provider.py.
Never prints tokens, client secrets, or credential file contents.
"""

import argparse
import os
from pathlib import Path
import sys

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from gmail_provider import GMAIL_SCOPES  # noqa: E402


def load_local_env(env_path: Path | None = None) -> None:
    """Load KEY=VALUE pairs from local .env into os.environ without overwriting existing vars."""
    target = env_path or (_HERE / ".env")
    if not target.is_file():
        return
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def resolve_bootstrap_paths(argv: list[str] | None = None) -> tuple[str, str]:
    """Load local .env (preserving shell overrides) and resolve credentials/token paths."""
    load_local_env()
    parser = argparse.ArgumentParser(
        description="One-time OAuth bootstrap for disposable test Gmail account."
    )
    parser.add_argument(
        "--credentials",
        default=os.getenv("GMAIL_CREDENTIALS_PATH", str(_HERE / "credentials.json")),
        help="Path to disposable desktop OAuth credentials.json",
    )
    parser.add_argument(
        "--token",
        default=os.getenv("GMAIL_TOKEN_PATH", str(_HERE / "token.json")),
        help="Output path for disposable token.json",
    )
    args = parser.parse_args(argv)
    return args.credentials, args.token


def run_oauth_bootstrap(credentials_path: str, token_path: str) -> list[str]:
    """Run InstalledAppFlow once and persist token.json without printing secrets."""
    cred_file = Path(credentials_path)
    tok_file = Path(token_path)

    if not credentials_path or not cred_file.is_file():
        raise FileNotFoundError(
            "Desktop OAuth credentials file not found at the configured path."
        )

    from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore

    flow = InstalledAppFlow.from_client_secrets_file(
        str(cred_file),
        scopes=list(GMAIL_SCOPES),
    )
    creds = flow.run_local_server(port=0)
    tok_file.parent.mkdir(parents=True, exist_ok=True)
    tok_file.write_text(creds.to_json(), encoding="utf-8")
    return list(GMAIL_SCOPES)


def main() -> None:
    credentials_path, token_path = resolve_bootstrap_paths()
    scopes = run_oauth_bootstrap(credentials_path, token_path)
    print(f"OAuth bootstrap complete. Token saved. Scopes: {', '.join(scopes)}")


if __name__ == "__main__":
    main()
