# Todo Skill

Slash commands and skill file for the todo MCP server.
Works in Claude Code, Claude Desktop, Claude chat, Cowork, and Codex.

## Install

```bash
chmod +x install.sh && ./install.sh
```

Then point it at your server:
```
/setup-todo http://YOUR_SERVER:8000
```

## Commands

| Command | What it does |
|---|---|
| `/setup-todo <url>` | Save server URL and test connection |
| `/todo <text> [tag] [priority] [due]` | Add a todo |
| `/next-todo` | Show the single most urgent open item |
| `/list-todo [filter]` | List todos — filter by tag, priority, overdue, done, or search |
| `/todo-done <id or text>` | Mark a todo as done |

## Manual install (no script)

**Claude Code slash commands** — copy the 5 `.md` files:
```bash
cp .claude/commands/*.md ~/.claude/commands/
```

**Claude chat / Cowork skill** — copy SKILL.md:
```bash
mkdir -p ~/.claude/skills/todo
cp SKILL.md ~/.claude/skills/todo/
```

**Codex**:

1. Add the MCP server in `~/.codex/config.toml`
2. Reuse `AGENTS.md.example` in your global or project `AGENTS.md`

Example:

```toml
[mcp_servers.todo]
url = "https://todo.yourdomain.com/mcp"
bearer_token_env_var = "TODO_MCP_TOKEN"
```

```bash
export TODO_MCP_TOKEN="YOUR_TOKEN"
```

**Other agents** — add `SKILL.md` content to the agent's system prompt, or
point the agent at the MCP server URL directly.

## Files

```
SKILL.md                          ← Claude chat / Cowork / skills system
AGENTS.md.example                 ← Codex instruction snippet
.claude/commands/setup-todo.md    ← /setup-todo slash command
.claude/commands/todo.md          ← /todo slash command
.claude/commands/next-todo.md     ← /next-todo slash command
.claude/commands/list-todo.md     ← /list-todo slash command
.claude/commands/todo-done.md    ← /todo-done slash command
install.sh                        ← installs everything to ~/.claude/
```

## Config

Server URL stored at: `~/.config/todo-mcp/url`
