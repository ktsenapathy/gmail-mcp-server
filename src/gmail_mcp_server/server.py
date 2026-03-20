"""
Gmail MCP Server
================
Exposes two MCP tools to any connected AI assistant (e.g. Claude Desktop):

  • get_unread_emails   – list unread inbox messages
  • create_draft_reply  – save a threaded draft reply (nothing is sent)

How MCP tools work
------------------
MCP (Model Context Protocol) lets an AI host (Claude Desktop, etc.) call
"tools" that live in a separate process.  The host sends a JSON-RPC request:

    {"method": "tools/call", "params": {"name": "get_unread_emails", "arguments": {...}}}

The server processes the request, calls the real Gmail API, and returns a
JSON-RPC response with a `content` list.  The AI sees the result as if it had
called a function – hence "tools as callable functions".

The @server.call_tool() decorator registers a function as the dispatcher;
@server.list_tools() tells the host what tools exist and their schemas.

Transport: stdio (default for Claude Desktop local servers).
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

import mcp.types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server
from dotenv import load_dotenv

from .auth import build_gmail_service
from .gmail_tools import create_draft_reply, get_unread_emails
from .context import load_style_guide, load_templates, search_knowledge_base

# Load .env so credentials paths can be set there instead of globally
load_dotenv()

# ── Server instance ───────────────────────────────────────────────────────────
# The Server object is the core of every MCP server.  Give it a name that
# humans and host applications can display.
server = Server("gmail-mcp")

# Lazy-initialised Gmail service (created on first tool call so auth errors
# surface as tool errors rather than crashing the server at startup).
_gmail_service = None


def _get_service():
    global _gmail_service
    if _gmail_service is None:
        _gmail_service = build_gmail_service()
    return _gmail_service


# ── Tool definitions ──────────────────────────────────────────────────────────
# list_tools() is called by the host at startup to discover available tools.
# Each ToolDefinition includes a JSON Schema for the tool's arguments so the
# LLM can produce correctly-typed calls.

@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="get_unread_emails",
            description=(
                "Fetch unread emails from the Gmail inbox. "
                "Returns sender, subject, date, body snippet, and IDs needed "
                "to create a reply draft."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of emails to return (1-50). Default 10.",
                        "default": 10,
                        "minimum": 1,
                        "maximum": 50,
                    }
                },
                "required": [],
            },
        ),
        # ── Stretch-goal context tools ─────────────────────────────────────────
        types.Tool(
            name="get_reply_context",
            description=(
                "Retrieve writing context to improve email replies: "
                "style guide, reply templates, and relevant knowledge-base snippets. "
                "Call this before create_draft_reply when you want guided, "
                "on-brand replies."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Keywords from the email subject/body to search the knowledge base.",
                    }
                },
                "required": ["query"],
            },
        ),
        types.Tool(
            name="create_draft_reply",
            description=(
                "Create a draft reply to an email in Gmail. "
                "The draft is saved but NOT sent – the user must review and "
                "send it manually. Uses thread_id and message_id from "
                "get_unread_emails to maintain threading."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "message_id": {
                        "type": "string",
                        "description": "The 'id' field of the email to reply to.",
                    },
                    "thread_id": {
                        "type": "string",
                        "description": "The 'thread_id' field of the email to reply to.",
                    },
                    "reply_body": {
                        "type": "string",
                        "description": "The plain-text body of the reply.",
                    },
                    "subject": {
                        "type": "string",
                        "description": (
                            "Optional subject override. "
                            "Defaults to 'Re: <original subject>'."
                        ),
                    },
                    "to": {
                        "type": "string",
                        "description": (
                            "Optional recipient override. "
                            "Defaults to the original sender."
                        ),
                    },
                },
                "required": ["message_id", "thread_id", "reply_body"],
            },
        ),
    ]


# ── Tool dispatcher ───────────────────────────────────────────────────────────
# call_tool() is invoked by the host whenever the LLM uses a tool.
# We pattern-match on the tool name and delegate to the gmail_tools module.

@server.call_tool()
async def call_tool(
    name: str, arguments: dict[str, Any]
) -> list[types.TextContent]:
    """
    Route a tool call to the correct implementation.

    MCP expects the return value to be a list of content blocks.
    We always return a single TextContent block containing JSON so the
    LLM can parse structured data easily.
    """
    try:
        service = _get_service()

        if name == "get_reply_context":
            query = arguments.get("query", "")
            result = {
                "style_guide": load_style_guide() or "(no style guide configured)",
                "templates": load_templates(),
                "knowledge_base_hits": search_knowledge_base(query),
            }

        elif name == "get_unread_emails":
            max_results = int(arguments.get("max_results", 10))
            emails = get_unread_emails(service, max_results=max_results)
            result = {
                "count": len(emails),
                "emails": emails,
            }

        elif name == "create_draft_reply":
            # Validate required args
            for required in ("message_id", "thread_id", "reply_body"):
                if required not in arguments:
                    raise ValueError(f"Missing required argument: {required}")

            draft = create_draft_reply(
                service=service,
                thread_id=arguments["thread_id"],
                message_id=arguments["message_id"],
                reply_body=arguments["reply_body"],
                subject=arguments.get("subject", ""),
                to=arguments.get("to", ""),
            )
            result = {
                "success": True,
                "draft": draft,
                "message": (
                    f"Draft saved (ID: {draft['draft_id']}). "
                    "Open Gmail to review and send."
                ),
            }

        else:
            raise ValueError(f"Unknown tool: {name}")

    except Exception as exc:
        # Surface errors as tool results (not transport-level failures) so the
        # LLM can inform the user rather than silently failing.
        result = {
            "error": True,
            "message": str(exc),
            "tool": name,
        }

    return [types.TextContent(type="text", text=json.dumps(result, indent=2))]


# ── Entry point ───────────────────────────────────────────────────────────────

async def _run():
    """Start the server using stdio transport (required by Claude Desktop)."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def main():
    """CLI entry point registered in pyproject.toml."""
    asyncio.run(_run())


if __name__ == "__main__":
    main()
