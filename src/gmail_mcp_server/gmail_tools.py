"""
Gmail helper functions called by the MCP tool handlers.

Each function returns plain Python dicts / strings so the MCP layer can
easily serialise them to JSON.
"""

import base64
import email as email_lib
import re
from email.mime.text import MIMEText
from typing import Any

from googleapiclient.errors import HttpError


# ── Helpers ───────────────────────────────────────────────────────────────────

def _decode_payload(payload: dict) -> str:
    """Recursively extract plain-text body from a Gmail message payload."""
    mime_type = payload.get("mimeType", "")

    if mime_type == "text/plain":
        data = payload.get("body", {}).get("data", "")
        if data:
            return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

    # multipart/* – recurse into each part
    if mime_type.startswith("multipart/"):
        for part in payload.get("parts", []):
            text = _decode_payload(part)
            if text:
                return text

    return ""


def _header(headers: list[dict], name: str) -> str:
    """Return the value of the first header matching *name* (case-insensitive)."""
    name_lower = name.lower()
    for h in headers:
        if h.get("name", "").lower() == name_lower:
            return h.get("value", "")
    return ""


def _strip_quoted_text(body: str) -> str:
    """Remove common reply-quote blocks (lines starting with >) to keep body clean."""
    lines = body.splitlines()
    clean = [ln for ln in lines if not ln.startswith(">")]
    return "\n".join(clean).strip()


# ── Tool implementations ───────────────────────────────────────────────────────

def get_unread_emails(service: Any, max_results: int = 10) -> list[dict]:
    """
    Return a list of unread messages from the inbox.

    Each item contains:
        id          – unique message ID (use for replies)
        thread_id   – thread/conversation ID (use for threading drafts)
        sender      – From header
        subject     – Subject header
        date        – Date header
        snippet     – Short preview from Gmail
        body        – Full plain-text body (up to ~10 KB, quoted text stripped)
    """
    try:
        # Only look in INBOX with UNREAD label
        response = (
            service.users()
            .messages()
            .list(
                userId="me",
                labelIds=["INBOX", "UNREAD"],
                maxResults=max_results,
            )
            .execute()
        )
    except HttpError as exc:
        raise RuntimeError(f"Gmail API error listing messages: {exc}") from exc

    messages = response.get("messages", [])
    if not messages:
        return []

    results = []
    for msg_ref in messages:
        try:
            msg = (
                service.users()
                .messages()
                .get(userId="me", id=msg_ref["id"], format="full")
                .execute()
            )
        except HttpError as exc:
            # Skip individual messages we can't read rather than aborting
            continue

        headers = msg.get("payload", {}).get("headers", [])
        body_raw = _decode_payload(msg.get("payload", {}))
        body = _strip_quoted_text(body_raw)

        results.append(
            {
                "id": msg["id"],
                "thread_id": msg["threadId"],
                "sender": _header(headers, "From"),
                "subject": _header(headers, "Subject"),
                "date": _header(headers, "Date"),
                "snippet": msg.get("snippet", ""),
                # Trim very long bodies so the LLM context stays manageable
                "body": body[:8000] if len(body) > 8000 else body,
            }
        )

    return results


def create_draft_reply(
    service: Any,
    thread_id: str,
    message_id: str,
    reply_body: str,
    subject: str = "",
    to: str = "",
) -> dict:
    """
    Create a threaded draft reply.

    The draft is saved in Gmail Drafts – nothing is sent automatically.

    Args:
        service:    Authenticated Gmail service object.
        thread_id:  Thread to attach the draft to (from get_unread_emails).
        message_id: Original message ID used for the In-Reply-To / References headers.
        reply_body: Plain-text reply content.
        subject:    Subject line; "Re: <original>" is prepended if not provided.
        to:         Recipient address; fetched from original message if omitted.

    Returns:
        A dict with: draft_id, thread_id, to, subject, preview (first 200 chars)
    """
    # Fetch original message to get reply-to headers
    try:
        original = (
            service.users()
            .messages()
            .get(userId="me", id=message_id, format="metadata",
                 metadataHeaders=["From", "Subject", "Message-ID"])
            .execute()
        )
    except HttpError as exc:
        raise RuntimeError(f"Could not fetch original message: {exc}") from exc

    headers = original.get("payload", {}).get("headers", [])
    original_from = _header(headers, "From")
    original_subject = _header(headers, "Subject")
    original_message_id = _header(headers, "Message-ID")

    # Build reply headers
    reply_to = to or original_from
    reply_subject = subject or (
        original_subject if original_subject.lower().startswith("re:")
        else f"Re: {original_subject}"
    )

    # Build MIME message
    mime_msg = MIMEText(reply_body, "plain", "utf-8")
    mime_msg["To"] = reply_to
    mime_msg["Subject"] = reply_subject
    # Threading headers so Gmail groups this draft in the right conversation
    if original_message_id:
        mime_msg["In-Reply-To"] = original_message_id
        mime_msg["References"] = original_message_id

    raw = base64.urlsafe_b64encode(mime_msg.as_bytes()).decode("utf-8")

    draft_body = {
        "message": {
            "threadId": thread_id,
            "raw": raw,
        }
    }

    try:
        draft = service.users().drafts().create(userId="me", body=draft_body).execute()
    except HttpError as exc:
        raise RuntimeError(f"Gmail API error creating draft: {exc}") from exc

    return {
        "draft_id": draft["id"],
        "thread_id": thread_id,
        "to": reply_to,
        "subject": reply_subject,
        "preview": reply_body[:200],
    }
