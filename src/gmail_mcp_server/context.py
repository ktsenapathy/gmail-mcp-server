"""
Stretch-goal: External context providers
=========================================
These helpers let the AI pull in reference material when composing replies:

  1. load_style_guide()   – Markdown / plain-text style guide from a local file
                            (can be swapped for a Google Docs export URL)
  2. load_templates()     – JSON reply templates from a local file
                            (can be swapped for a Notion database export)
  3. search_knowledge_base() – Simple keyword search over a directory of .txt/.md
                               files (simulates a local RAG knowledge base)

How to extend to real cloud sources
-------------------------------------
Google Docs:
    1. Enable the Google Docs API in your Cloud project.
    2. Add 'https://www.googleapis.com/auth/documents.readonly' to SCOPES in auth.py.
    3. Call docs_service.documents().get(documentId=DOC_ID).execute() and walk
       the 'body.content' list, extracting paragraph text.

Notion:
    1. Create a Notion integration at https://www.notion.so/my-integrations.
    2. pip install notion-client
    3. Use notion_client.Client(auth=os.environ["NOTION_TOKEN"]) and query a
       database: client.databases.query(database_id=DB_ID).
"""

import json
import os
from pathlib import Path
from typing import Optional


# Paths can be overridden via environment variables
STYLE_GUIDE_PATH = Path(os.environ.get("STYLE_GUIDE_PATH", "context/style_guide.md"))
TEMPLATES_PATH = Path(os.environ.get("TEMPLATES_PATH", "context/templates.json"))
KNOWLEDGE_BASE_DIR = Path(os.environ.get("KNOWLEDGE_BASE_DIR", "context/knowledge_base"))


def load_style_guide() -> str:
    """
    Return the email style guide as a string.

    Looks for a Markdown file at STYLE_GUIDE_PATH.  Returns an empty string
    (not an error) if the file doesn't exist so the server degrades gracefully.
    """
    if not STYLE_GUIDE_PATH.exists():
        return ""
    return STYLE_GUIDE_PATH.read_text(encoding="utf-8")


def load_templates() -> list[dict]:
    """
    Return reply templates as a list of dicts.

    Expected JSON format:
        [
          {
            "name": "Meeting confirmation",
            "trigger": "meeting",
            "template": "Hi {name},\n\nConfirmed for {date} at {time}. ..."
          },
          ...
        ]
    """
    if not TEMPLATES_PATH.exists():
        return []
    try:
        return json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def search_knowledge_base(query: str, max_results: int = 3) -> list[dict]:
    """
    Search local .md / .txt files for lines matching any query keyword.

    Returns a list of:
        {"file": <filename>, "line": <line number>, "text": <matching line>}

    This is a simple keyword search – good enough for a demo.  For production,
    replace with a vector-search library (e.g. chromadb, hnswlib) or a
    managed service.
    """
    if not KNOWLEDGE_BASE_DIR.exists():
        return []

    keywords = [k.lower() for k in query.split() if len(k) > 2]
    if not keywords:
        return []

    hits = []
    for filepath in KNOWLEDGE_BASE_DIR.rglob("*"):
        if filepath.suffix not in {".md", ".txt"}:
            continue
        try:
            lines = filepath.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for lineno, line in enumerate(lines, start=1):
            lower = line.lower()
            if any(kw in lower for kw in keywords):
                hits.append(
                    {
                        "file": filepath.name,
                        "line": lineno,
                        "text": line.strip(),
                    }
                )
                if len(hits) >= max_results * 5:  # cap inner loop early
                    break

    # Return top max_results hits
    return hits[:max_results]
