# /setup-todo

## Triggers
Use this command when the user says any of:
"setup-todo", "setup todo", "configure todo", "connect todo server",
"set my todo url", "install todo", "point todo at", "todo server url",
"where is my todo server", "change todo server"

## What to do

1. Get the URL from the argument, or ask if not provided.

2. Save and test:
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

3. Report: URL saved + tools found, or explain the error if unreachable.

## Examples
```
/setup-todo http://192.168.1.10:8000
/setup-todo https://todo.yourdomain.com
/setup-todo                              <- asks for URL if not provided
```