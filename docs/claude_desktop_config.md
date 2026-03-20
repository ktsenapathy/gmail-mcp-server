# Claude Desktop Configuration

This document explains how to connect the Gmail MCP server to Claude Desktop.

---

## How Claude Desktop loads MCP servers

Claude Desktop reads `claude_desktop_config.json` at startup.  Each entry
in `mcpServers` describes a local process to launch.  Claude Desktop:

1. Starts the process when Claude Desktop opens.
2. Communicates via **stdio** (stdin/stdout JSON-RPC).
3. Calls `tools/list` to discover available tools.
4. Calls `tools/call` whenever the LLM decides to use a tool.

---

## Locating claude_desktop_config.json

| Platform | Path |
|----------|------|
| macOS    | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Windows  | `%APPDATA%\Claude\claude_desktop_config.json` |
| Linux    | `~/.config/Claude/claude_desktop_config.json` |

Create the file if it does not exist.

---

## Configuration

Replace `/absolute/path/to/gmail-mcp-server` with the real path on your machine.

```json
{
  "mcpServers": {
    "gmail": {
      "command": "/absolute/path/to/gmail-mcp-server/.venv/bin/python",
      "args": [
        "-m",
        "gmail_mcp_server.server"
      ],
      "cwd": "/absolute/path/to/gmail-mcp-server",
      "env": {
        "GMAIL_CREDENTIALS_PATH": "/absolute/path/to/gmail-mcp-server/credentials.json",
        "GMAIL_TOKEN_PATH": "/absolute/path/to/gmail-mcp-server/token.pickle",
        "STYLE_GUIDE_PATH": "/absolute/path/to/gmail-mcp-server/context/style_guide.md",
        "TEMPLATES_PATH": "/absolute/path/to/gmail-mcp-server/context/templates.json",
        "KNOWLEDGE_BASE_DIR": "/absolute/path/to/gmail-mcp-server/context/knowledge_base"
      }
    }
  }
}
```

> **Why absolute paths?** Claude Desktop may start the server from a different
> working directory than you expect.  Using absolute paths for credentials and
> context files avoids "file not found" errors.

---

## Quick-find helper (macOS / Linux)

```bash
# Print the absolute path to use in the config
pwd   # run from inside the gmail-mcp-server directory
```

---

## Verifying the connection

1. Restart Claude Desktop after editing the config.
2. Open a new conversation.
3. Type: `What tools do you have available?`
4. Claude should list `get_unread_emails`, `create_draft_reply`, and
   `get_reply_context`.

If the tools don't appear, check:
- The `command` path points to the `.venv/bin/python` inside the project.
- You have run `scripts/auth_check.py` to create `token.pickle`.
- Claude Desktop's logs: **Help → Show Logs** (macOS) or check `%TEMP%\Claude\`.

---

## Example prompts

### Read emails
```
Check my unread emails and summarise what needs urgent attention.
```

### Draft a reply with context
```
I have an email from alex@example.com about a refund request.
Use the style guide and knowledge base to draft a reply.
```

### Full workflow
```
1. Fetch my 5 most recent unread emails.
2. For the one about the meeting invite, draft a confirmation reply.
3. Save it as a draft – don't send it.
```

---

## Screenshot walkthrough

> Replace the placeholder images below with real screenshots from your setup.

**Step 1 – Tools discovered**

![Claude Desktop showing gmail tools in the tool list](./screenshots/tools_discovered.png)

**Step 2 – Reading emails**

![Claude listing unread emails from Gmail](./screenshots/read_emails.png)

**Step 3 – Draft created**

![Claude confirming a draft was saved in Gmail](./screenshots/draft_created.png)
