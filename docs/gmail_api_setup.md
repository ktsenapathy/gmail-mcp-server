# Gmail API Setup Guide

This guide walks you through every step needed to authorise your MCP server
to access Gmail.

---

## 1. Create a Google Cloud project

1. Go to [console.cloud.google.com](https://console.cloud.google.com).
2. Click **Select a project → New Project**.
3. Give it a name (e.g. `gmail-mcp`) and click **Create**.

---

## 2. Enable the Gmail API

1. In the left sidebar go to **APIs & Services → Library**.
2. Search for **Gmail API** and click on it.
3. Click **Enable**.

---

## 3. Configure the OAuth consent screen

Before creating credentials you must tell Google what your app is and what
data it needs.

1. Go to **APIs & Services → OAuth consent screen**.
2. Select **External** (unless you have a Google Workspace org – use Internal then).
3. Fill in:
   - App name: `Gmail MCP Server`
   - User support email: your Gmail address
   - Developer contact email: your Gmail address
4. Click **Save and Continue**.
5. On the **Scopes** page click **Add or remove scopes** and add:

   | Scope | Purpose |
   |-------|---------|
   | `https://www.googleapis.com/auth/gmail.readonly` | Read messages and metadata |
   | `https://www.googleapis.com/auth/gmail.compose` | Create and modify drafts |

6. Click **Save and Continue**.
7. On the **Test users** page add your Gmail address.
   *(While the app is in Testing status only listed users can authenticate.)*
8. Click **Save and Continue → Back to Dashboard**.

---

## 4. Create OAuth 2.0 credentials

1. Go to **APIs & Services → Credentials**.
2. Click **+ Create Credentials → OAuth client ID**.
3. Application type: **Desktop app**.
4. Name: `Gmail MCP Local`.
5. Click **Create**.
6. Click **Download JSON** on the confirmation dialog.
7. Rename the downloaded file to `credentials.json` and copy it to the
   project root (`gmail-mcp-server/credentials.json`).

---

## 5. Understanding the OAuth scopes

### `gmail.readonly`
- Grants read-only access to all messages and settings.
- Used by `get_unread_emails` to list and read message content.
- Cannot modify, send, or delete any email.

### `gmail.compose`
- Grants permission to create, read, update, and delete drafts.
- Also allows sending email (but our server never calls `messages.send`).
- Used by `create_draft_reply` to save threaded drafts.

> **Principle of least privilege**: we deliberately do not request
> `gmail.modify` (which would allow label changes, moves, deletions) or
> `mail.google.com` (full access).

---

## 6. First-time authentication

After copying `credentials.json`, run the auth-check script once:

```bash
source .venv/bin/activate
python scripts/auth_check.py
```

This opens your browser, shows the Google consent screen, and after you
approve it saves `token.pickle`.  The MCP server loads this token on every
subsequent start.

### What is token.pickle?
It stores:
- Your **access token** (expires hourly – refreshed automatically).
- Your **refresh token** (long-lived – used to get new access tokens silently).

Keep it private – add it to `.gitignore`.

---

## 7. Re-authentication

If you add new scopes later:
1. Delete `token.pickle`.
2. Run `python scripts/auth_check.py` again.
3. Approve the new permissions in the browser.

---

## 8. Troubleshooting

| Error | Fix |
|-------|-----|
| `credentials.json not found` | Download from Cloud Console and place in project root |
| `Access blocked: app not verified` | Add your email as a Test User in OAuth consent screen |
| `Token has been expired or revoked` | Delete `token.pickle` and re-run `auth_check.py` |
| `insufficient_scope` | Delete `token.pickle`, add scope to `SCOPES` in `auth.py`, re-run `auth_check.py` |
| `quota exceeded` | Gmail free tier: 1 billion quota units/day; reading a message costs ~5 units |
