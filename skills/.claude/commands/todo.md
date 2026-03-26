# /todo

## Triggers
Use this command when the user says any of:
"todo:", "todo <anything>", "add todo", "add a todo", "add to my list",
"add to todo list", "add task", "remind me to", "don't let me forget",
"note to self", "put X on my list", "add X to the list", "new todo",
"create todo", "create a task", "log a todo", "jot this down",
"make a note", "I need to", "I should", "remember to"

## Argument parsing

Extract from freeform input:
- **text**: the todo itself (required)
- **tag**: any category label the user mentions (optional)
- **priority**: high | med | low (optional)
- **due**: resolve "today", "tomorrow", day names to YYYY-MM-DD (optional)

## What to do

Read URL:
```bash
URL=$(cat ~/.config/todo-mcp/url 2>/dev/null || echo "")
[ -z "$URL" ] && echo "Run /setup-todo first" && exit 1
```

Call todo_add (MCP direct if available, else curl):
```bash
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

Omit null fields. Confirm with a one-liner: text added, tag, priority, due.

## Examples
```
/todo buy milk
/todo submit quarterly report, work, high, due 2026-04-01
/todo call accountant, finance, high
/todo fix login bug, work, high
```