#!/usr/bin/env python3
"""
Run this script once to trigger the OAuth consent flow and verify credentials.

Usage:
    source .venv/bin/activate
    python scripts/auth_check.py

A browser window will open asking you to grant Gmail access.  After approval,
token.pickle is saved and the script prints the authenticated Gmail address.
"""

import sys
from pathlib import Path

# Allow running from the scripts/ directory
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from gmail_mcp_server.auth import build_gmail_service

print("Attempting Gmail authentication…")
service = build_gmail_service()

profile = service.users().getProfile(userId="me").execute()
print(f"\n✓ Authenticated as: {profile['emailAddress']}")
print(f"  Total messages: {profile['messagesTotal']}")
print(f"  Total threads:  {profile['threadsTotal']}")
print("\ntoken.pickle saved. Your MCP server is ready to use.")
