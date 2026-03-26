---
name: todo
description: >
  Peter's personal todo list. Use this skill whenever the user says anything
  related to tasks, todos, reminders, or action items. Trigger phrases include:

  SETUP: "setup-todo", "setup todo", "configure todo", "connect todo server",
  "set todo url", "install todo", "todo server url", "point todo at"

  ADD: "todo:", "add todo", "add a todo", "add to my list", "add to todo",
  "add task", "remind me to", "don't let me forget", "note to self",
  "put X on my list", "add X to the list", "new todo", "create todo",
  "create a task", "log a todo", "jot down", "make a note"

  NEXT: "next-todo", "next todo", "what's next", "what should I work on",
  "what's most important", "what's my next task", "top of my list",
  "what's first", "most urgent", "what should I do now", "what's due",
  "what's overdue", "anything urgent", "highest priority", "what's pressing"

  LIST: "list-todo", "list todo", "show todo", "show todos", "show my list",
  "show my tasks", "my todos", "my tasks", "todo list", "task list",
  "what's on my plate", "what do I have", "what's pending", "open tasks",
  "outstanding tasks", "what have I got", "what's left", "give me my todos",
  "todo summary", "task summary", "how many todos", "todo stats",
  "show ASF todos", "show Finance todos", "show Quant todos",
  "show high priority todos", "overdue todos", "completed todos"

  COMPLETE: "mark X done", "complete X", "tick off X", "finished X",
  "done with X", "close todo", "resolve todo", "X is done", "knock off X"

  DELETE: "delete todo", "remove todo", "remove task", "drop that todo"

  Always use this skill — don't answer from memory. The live server is the
  source of truth.
---

# Todo skill

All todo data lives on Peter's self-hosted MCP server. Tools available:
`todo_add`, `todo_list`, `todo_complete`, `todo_update`, `todo_delete`, `todo_stats`.

If MCP tools are in context, call them directly.
Otherwise use curl fallback with the saved URL at `~/.config/todo-mcp/url`.

---

## Command routing

| What the user says | Command |
|---|---|
| "setup-todo", "setup todo", "configure todo", "set todo url", "todo server url" | setup-todo |
| "todo:", "add todo", "add a todo", "add task", "remind me to", "note to self", "don't let me forget", "put X on my list", "new todo" | todo (add) |
| "next-todo", "next todo", "what's next", "what should I work on", "most urgent", "what's due", "what's overdue", "highest priority", "what should I do now" | next-todo |
| "list-todo", "show todos", "show my todos", "my tasks", "what's on my plate", "todo summary", "todo stats", "show [tag] todos", "open tasks" | list-todo |
| "todo-done", "mark X done", "complete X", "tick off X", "X is done", "finished X", "done with X" | todo-done → `todo_complete` |
| "delete todo", "remove todo", "drop that todo" | delete → `todo_delete` (confirm first) |

---

## setup-todo

Save the server URL and test connection:

```bash
mkdir -p ~/.config/todo-mcp
echo "URL" > ~/.config/todo-mcp/url
curl -s --max-time 5 \
  -X POST "$(cat ~/.config/todo-mcp/url)/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' \
  | grep -o '"name":"[^"]*"' | sed 's/"name":"//;s/"//'
```

Report back: URL saved + tool count. If it fails, explain why.

---

## todo (add)

Parse the input for text, tag, priority, and due date. Infer tag from context
if obvious (e.g. "Audy" → ASF, "SMSF" → Quant, "FBT" → Finance).

**MCP direct:** call `todo_add` with parsed fields.

**Curl fallback:**
```bash
URL=$(cat ~/.config/todo-mcp/url 2>/dev/null || echo "")
[ -z "$URL" ] && echo "Run setup-todo first" && exit 1
curl -s -N -X POST "$URL/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":{\"name\":\"todo_add\",\"arguments\":{\"params\":{\"text\":\"TEXT\",\"tag\":\"TAG\",\"priority\":\"PRIORITY\",\"due\":\"DUE\"}}}}" \
  | grep '^data:' | python3 -c "
import sys,json
d=json.loads(sys.stdin.read()[5:])
for c in d.get('result',{}).get('content',[]):
    if c.get('type')=='text': print(c['text'])"
```

Omit null fields. Confirm what was added.

---

## next-todo

Priority order: overdue (oldest first) → high with due date → high → med.

**MCP direct:** call `todo_list` with `done: false`, pick top item by priority order.

**Curl fallback:**
```bash
URL=$(cat ~/.config/todo-mcp/url 2>/dev/null || echo "")
curl -s -N -X POST "$URL/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"todo_list","arguments":{"params":{"done":false}}}}' \
  | grep '^data:' | python3 -c "
import sys,json
d=json.loads(sys.stdin.read()[5:])
for c in d.get('result',{}).get('content',[]):
    if c.get('type')=='text': print(c['text'])"
```

Present the single top item clearly. Offer to mark it done or show the full list.

---

## list-todo

Build filter from the user's argument.

**MCP direct:** call `todo_list` + `todo_stats` for the header.

**Curl fallback:**
```bash
URL=$(cat ~/.config/todo-mcp/url 2>/dev/null || echo "")
curl -s -N -X POST "$URL/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"todo_list","arguments":{"params":FILTER}}}' \
  | grep '^data:' | python3 -c "
import sys,json
d=json.loads(sys.stdin.read()[5:])
for c in d.get('result',{}).get('content',[]):
    if c.get('type')=='text': print(c['text'])"
```

Filter map:
- no arg / "all" → `{"done": false}`
- tag name (ASF, Finance, Quant, Muir, Unhedged) → `{"tag": "TAG", "done": false}`
- "high" / "med" / "low" → `{"priority": "LEVEL", "done": false}`
- "overdue" → `{"overdue": true}`
- "done" / "completed" → `{"done": true}`
- any other word → `{"search": "WORD", "done": false}`

Show stats header, then list grouped by tag.

---

## complete / delete

**Complete:** find by ID or text search → `todo_complete`.
If ambiguous (multiple matches), list them and ask.

**Delete:** find by ID or text search → confirm ("Delete '[text]'? Yes/no") → `todo_delete`.

---

## Config

Server URL: `~/.config/todo-mcp/url`
If missing, tell the user to run setup-todo.
