"""
Gmail OAuth 2.0 authentication module.

Handles the OAuth flow for Gmail API access:
  - gmail.readonly  – read messages and metadata
  - gmail.compose   – create and send drafts
"""

import os
import json
import pickle
from pathlib import Path
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# Scopes required by our two tools.
# Adding a scope later requires deleting token.pickle and re-authenticating.
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]

# Default paths (can be overridden via environment variables)
DEFAULT_CREDENTIALS_PATH = Path("credentials.json")
DEFAULT_TOKEN_PATH = Path("token.pickle")


def get_credentials(
    credentials_path: Optional[Path] = None,
    token_path: Optional[Path] = None,
) -> Credentials:
    """
    Load or refresh OAuth 2.0 credentials.

    Flow:
      1. If a cached token.pickle exists and is valid, use it.
      2. If the token is expired but has a refresh token, refresh it silently.
      3. Otherwise run the full browser-based OAuth consent flow.

    Args:
        credentials_path: Path to the client secrets JSON downloaded from
                          Google Cloud Console.
        token_path:        Where to cache the user token between runs.

    Returns:
        A valid google.oauth2.credentials.Credentials object.
    """
    creds_file = credentials_path or Path(
        os.environ.get("GMAIL_CREDENTIALS_PATH", DEFAULT_CREDENTIALS_PATH)
    )
    token_file = token_path or Path(
        os.environ.get("GMAIL_TOKEN_PATH", DEFAULT_TOKEN_PATH)
    )

    creds: Optional[Credentials] = None

    # ── Step 1: try the cached token ──────────────────────────────────────────
    if token_file.exists():
        with open(token_file, "rb") as f:
            creds = pickle.load(f)

    # ── Step 2: refresh if expired ────────────────────────────────────────────
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    # ── Step 3: full OAuth consent flow ───────────────────────────────────────
    elif not creds or not creds.valid:
        if not creds_file.exists():
            raise FileNotFoundError(
                f"credentials.json not found at '{creds_file}'. "
                "Download it from Google Cloud Console > APIs & Services > "
                "Credentials and place it in the project root (or set "
                "GMAIL_CREDENTIALS_PATH)."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(creds_file), SCOPES)
        creds = flow.run_local_server(port=0)

    # Persist the (possibly refreshed) token for next time
    with open(token_file, "wb") as f:
        pickle.dump(creds, f)

    return creds


def build_gmail_service(credentials_path: Optional[Path] = None):
    """
    Return an authenticated Gmail API service object.

    Usage:
        service = build_gmail_service()
        results = service.users().messages().list(userId='me').execute()
    """
    creds = get_credentials(credentials_path=credentials_path)
    return build("gmail", "v1", credentials=creds)
