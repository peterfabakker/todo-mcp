# /todo-done

## Triggers
Use this command when the user says any of:
"todo-done", "todo done", "mark done", "mark X done", "complete X",
"tick off X", "finished X", "done with X", "close todo", "resolve todo",
"X is done", "knock off X", "that's done", "just finished X",
"cross that off", "check off X"

## What to do

Read URL:
```bash
URL=$(cat ~/.config/todo-mcp/url 2>/dev/null || echo "")
[ -z "$URL" ] && echo "Run /setup-todo first" && exit 1
```

1. If the user gave an ID, call `todo_complete` directly.
2. If the user gave text instead of an ID, search for it first:

```bash
curl -s -N -X POST "$URL/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"todo_list","arguments":{"params":{"done":false,"search":"SEARCH_TEXT"}}}}' \
  | grep '^data:' | python3 -c "
import sys,json
d=json.loads(sys.stdin.read()[5:])
for c in d.get('result',{}).get('content',[]):
    if c.get('type')=='text': print(c['text'])"
```

3. If one match: complete it (MCP direct if available, else curl):

```bash
curl -s -N -X POST "$URL/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"todo_complete","arguments":{"id":ID}}}' \
  | grep '^data:' | python3 -c "
import sys,json
d=json.loads(sys.stdin.read()[5:])
for c in d.get('result',{}).get('content',[]):
    if c.get('type')=='text': print(c['text'])"
```

4. If multiple matches: list them and ask which one.
5. If no matches: tell the user and suggest `/list-todo`.

Confirm with a one-liner: what was completed.

## Examples
```
/todo-done 42
/todo-done buy milk
mark the quarterly report done
finished the login bug
that's done
```
