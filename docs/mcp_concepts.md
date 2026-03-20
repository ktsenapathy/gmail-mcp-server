# Model Context Protocol – Concepts & How Tools Work

A reference guide explaining what MCP is and how the tool mechanism works,
grounded in the code in this repository.

---

## What is MCP?

The **Model Context Protocol** is an open standard (introduced by Anthropic)
that defines how an AI assistant can interact with external systems.  Think of
it as USB-C for AI integrations: any compliant host (Claude Desktop, Claude
API with tool use, etc.) can connect to any compliant server without custom
adapters.

```
┌─────────────────────┐        JSON-RPC 2.0 over stdio        ┌─────────────────────┐
│   AI Host           │ ──────────────────────────────────────▶│   MCP Server        │
│  (Claude Desktop)   │ ◀──────────────────────────────────── │  (this project)     │
│                     │                                         │                     │
│  Sends: tools/call  │                                         │  Handles: Gmail API │
│  Reads: tool result │                                         │  Returns: JSON data │
└─────────────────────┘                                         └─────────────────────┘
```

---

## The three MCP primitives

| Primitive | Purpose | Used in this project? |
|-----------|---------|----------------------|
| **Tools** | Callable functions the LLM can invoke | ✅ Yes – all three tools |
| **Resources** | Data the LLM can read (like files) | No (could expose email archive) |
| **Prompts** | Reusable prompt templates | No (could add reply templates) |

---

## How tools work as callable functions

### 1. Discovery (`tools/list`)

When the host starts, it calls `tools/list`.  Our server responds via the
`@server.list_tools()` handler in `server.py`:

```python
@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="get_unread_emails",
            description="Fetch unread emails from the Gmail inbox.",
            inputSchema={           # ← JSON Schema describing valid arguments
                "type": "object",
                "properties": {
                    "max_results": {"type": "integer", "default": 10}
                }
            },
        ),
        ...
    ]
```

The LLM receives this schema.  It uses it to:
- Decide *when* to call the tool (from the description).
- Know *what arguments to pass* (from the JSON Schema).
- Validate its own output before sending.

### 2. Invocation (`tools/call`)

When the LLM decides to use a tool, the host sends:

```json
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "params": {
    "name": "get_unread_emails",
    "arguments": { "max_results": 5 }
  },
  "id": 1
}
```

Our `@server.call_tool()` handler receives `(name, arguments)` and dispatches:

```python
@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    if name == "get_unread_emails":
        emails = get_unread_emails(service, max_results=arguments["max_results"])
        return [types.TextContent(type="text", text=json.dumps(emails))]
```

### 3. Result consumption

The host receives a `content` list.  Each item has a `type` field:
- `text` – plain text or JSON string (what we return)
- `image` – base64-encoded image
- `resource` – reference to an MCP resource

The LLM reads the text content and incorporates it into its response to the
user – exactly as if it had called a Python function.

---

## Transport: stdio

Claude Desktop uses **stdio transport**: the server reads JSON-RPC requests
from `stdin` and writes responses to `stdout`.  Logs must go to `stderr` or a
file (never `stdout`).

```python
async with stdio_server() as (read_stream, write_stream):
    await server.run(read_stream, write_stream, ...)
```

Other transports exist (HTTP + SSE for remote servers) but are not needed for
a local Claude Desktop integration.

---

## Error handling in tools

MCP distinguishes between two error types:

| Type | When to use | How |
|------|-------------|-----|
| **Tool error** | The tool ran but got a bad result | Return `{"error": true, "message": "..."}` in content |
| **Protocol error** | The server itself crashed | Raise an exception – MCP SDK wraps it in an error response |

We always catch exceptions and return them as tool errors so Claude can tell
the user what went wrong gracefully.

---

## Sequence diagram – full tool call

```
User              Claude Desktop        MCP Server           Gmail API
 │                     │                    │                    │
 │  "Read my emails"   │                    │                    │
 │────────────────────▶│                    │                    │
 │                     │  tools/call        │                    │
 │                     │  get_unread_emails │                    │
 │                     │───────────────────▶│                    │
 │                     │                    │  messages.list()   │
 │                     │                    │───────────────────▶│
 │                     │                    │  [{id, threadId}]  │
 │                     │                    │◀───────────────────│
 │                     │                    │  messages.get(id)  │
 │                     │                    │───────────────────▶│
 │                     │                    │  {headers, body}   │
 │                     │                    │◀───────────────────│
 │                     │  TextContent (JSON)│                    │
 │                     │◀───────────────────│                    │
 │  "You have 3 unread │                    │                    │
 │   emails: ..."      │                    │                    │
 │◀────────────────────│                    │                    │
```
