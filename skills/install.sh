#!/bin/bash
set -e

SKILL_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "Installing todo skill..."

# Claude Code / Claude Desktop slash commands
CLAUDE_CMD_DIR="$HOME/.claude/commands"
mkdir -p "$CLAUDE_CMD_DIR"
cp "$SKILL_DIR/.claude/commands/"*.md "$CLAUDE_CMD_DIR/"
echo "  ✓ Slash commands → $CLAUDE_CMD_DIR"

# Claude chat / Cowork skill
SKILL_DEST_DIR="$HOME/.claude/skills/todo"
mkdir -p "$SKILL_DEST_DIR"
cp "$SKILL_DIR/SKILL.md" "$SKILL_DEST_DIR/"
echo "  ✓ Skill → $SKILL_DEST_DIR"

echo ""
echo "Done. Now run: /setup-todo http://YOUR_SERVER:8000"
echo ""
echo "For Codex, see:"
echo "  - $SKILL_DIR/AGENTS.md.example"
echo "  - $(dirname "$SKILL_DIR")/codex-config.toml.example"
