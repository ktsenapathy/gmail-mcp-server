#!/usr/bin/env bash
# =============================================================================
# Gmail MCP Server – setup script
# Run once after cloning: bash scripts/setup.sh
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "==> Creating virtual environment..."
python3 -m venv .venv

echo "==> Activating virtual environment..."
source .venv/bin/activate

echo "==> Installing dependencies..."
pip install --upgrade pip --quiet
pip install -e ".[dev]" --quiet 2>/dev/null || pip install -e . --quiet

echo "==> Copying .env.example to .env (if not already present)..."
[ -f .env ] || cp .env.example .env

echo ""
echo "✓ Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Copy your credentials.json from Google Cloud Console into this directory."
echo "  2. Activate the venv: source .venv/bin/activate"
echo "  3. Run the OAuth flow once: python -m gmail_mcp_server.auth"
echo "     (opens a browser window; approves access; saves token.pickle)"
echo "  4. Test the server: gmail-mcp"
echo ""
echo "Then configure Claude Desktop (see docs/claude_desktop_config.md)."
