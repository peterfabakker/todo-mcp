import asyncio
import hmac
import json
import os
import tempfile
from datetime import date
from typing import Literal, Optional

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field, ConfigDict, field_validator
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

# ---------------------------------------------------------------------------
# Storage — JSON file in a Docker volume
# ---------------------------------------------------------------------------

DATA_FILE = os.environ.get("TODO_DATA_FILE", "/data/todos.json")
_lock = asyncio.Lock()
_id_counter = 0  # monotonic counter, seeded from existing data on first read


def _read_sync() -> list[dict]:
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE) as f:
        return json.load(f)


def _write_sync(todos: list[dict]) -> None:
    dir_ = os.path.dirname(DATA_FILE)
    os.makedirs(dir_, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dir_, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(todos, f, indent=2)
        os.replace(tmp, DATA_FILE)
    except BaseException:
        os.unlink(tmp)
        raise


def _next_id(todos: list[dict]) -> int:
    global _id_counter
    if _id_counter == 0 and todos:
        _id_counter = max(t["id"] for t in todos)
    _id_counter += 1
    return _id_counter


# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------

PORT = int(os.environ.get("PORT", 8000))
AUTH_TOKEN = os.environ.get("AUTH_TOKEN", "")

mcp = FastMCP("todo_mcp", host="0.0.0.0", port=PORT, stateless_http=True)


# ---------------------------------------------------------------------------
# Bearer token auth middleware
# ---------------------------------------------------------------------------

class BearerAuthMiddleware(BaseHTTPMiddleware):
    """Require Authorization: Bearer <token> on all requests (except /health).

    If AUTH_TOKEN is empty, auth is disabled and all requests pass through.
    """

    async def dispatch(self, request, call_next):
        if not AUTH_TOKEN:
            return await call_next(request)
        if request.url.path == "/health":
            return await call_next(request)
        auth = request.headers.get("authorization", "")
        if not hmac.compare_digest(auth, f"Bearer {AUTH_TOKEN}"):
            return JSONResponse(
                {"error": "Unauthorized"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        return await call_next(request)


# ---------------------------------------------------------------------------
# Input models
# ---------------------------------------------------------------------------

Priority = Literal["high", "med", "low"]


def _validate_due(v: Optional[str]) -> Optional[str]:
    if v is not None and v != "":
        date.fromisoformat(v)  # raises ValueError for invalid dates
    return v


class AddTodoInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    text: str = Field(..., description="The todo text", min_length=1, max_length=500)
    tag: Optional[str] = Field(
        default=None, description="Category tag", max_length=30,
    )
    priority: Optional[Priority] = Field(
        default=None, description="Priority level: 'high', 'med', or 'low'",
    )
    due: Optional[str] = Field(
        default=None, description="Due date in YYYY-MM-DD format",
    )

    @field_validator("due")
    @classmethod
    def check_due(cls, v: Optional[str]) -> Optional[str]:
        return _validate_due(v)


class UpdateTodoInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    id: int = Field(..., description="Todo reference number from todo_list, or the internal todo ID")
    text: Optional[str] = Field(default=None, description="New text", max_length=500)
    done: Optional[bool] = Field(default=None, description="Mark complete (true) or reopen (false)")
    tag: Optional[str] = Field(default=None, description="New tag", max_length=30)
    priority: Optional[Priority] = Field(default=None, description="New priority: 'high', 'med', or 'low'")
    due: Optional[str] = Field(default=None, description="New due date YYYY-MM-DD, or '' to clear")

    @field_validator("due")
    @classmethod
    def check_due(cls, v: Optional[str]) -> Optional[str]:
        return _validate_due(v)


class ListTodosInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tag: Optional[str] = Field(default=None, description="Filter by tag")
    priority: Optional[Priority] = Field(default=None, description="Filter by priority: 'high', 'med', or 'low'")
    done: Optional[bool] = Field(default=None, description="Filter by status: true=done, false=open, omit=all")
    overdue: Optional[bool] = Field(default=None, description="If true, return only overdue items")
    search: Optional[str] = Field(default=None, description="Text search across todo text and tags")


class DeleteTodoInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(..., description="Todo reference number from todo_list, or the internal todo ID")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_overdue(todo: dict) -> bool:
    due = todo.get("due")
    return bool(due and not todo.get("done") and due < date.today().isoformat())


def _open_todos(todos: list[dict]) -> list[dict]:
    return [todo for todo in todos if not todo.get("done")]


def _reference_for_todo(todo: dict, todos: list[dict]) -> Optional[int]:
    for index, candidate in enumerate(_open_todos(todos), start=1):
        if candidate["id"] == todo["id"]:
            return index
    return None


def _resolve_todo_reference(reference: int, todos: list[dict]) -> Optional[dict]:
    open_todos = _open_todos(todos)
    if 1 <= reference <= len(open_todos):
        return open_todos[reference - 1]

    for todo in todos:
        if todo["id"] == reference:
            return todo

    if 1 <= reference <= len(todos):
        return todos[reference - 1]

    return None


def _format_todo(t: dict, reference: Optional[int] = None) -> str:
    status = "\u2713" if t.get("done") else ("\u26a0" if _is_overdue(t) else "\u25cb")
    ref_label = f"#{reference}" if reference is not None else "#?"
    parts = [f"{ref_label} {status} {t['text']}"]
    meta = []
    if t.get("priority"):
        meta.append(f"priority:{t['priority']}")
    if t.get("tag"):
        meta.append(f"tag:{t['tag']}")
    if t.get("due"):
        label = "OVERDUE" if _is_overdue(t) else "due"
        meta.append(f"{label}:{t['due']}")
    if meta:
        parts.append("  " + "  ".join(meta))
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool(
    name="todo_list",
    annotations={
        "title": "List Todos",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def todo_list(params: ListTodosInput) -> str:
    """Use this when the user wants to see, search, or filter their todos.

    Returns all todos matching the given filters. Omit all filters to get
    everything. Use `done=false` for open items, `overdue=true` for urgent late
    work, `tag` for category views, `priority` for triage, and `search` for
    text lookup. Each todo shows a short `#` reference, status, text, priority,
    tag, and due date.
    """
    async with _lock:
        todos = await asyncio.to_thread(_read_sync)

    filtered = todos

    if params.done is not None:
        filtered = [t for t in filtered if bool(t.get("done")) == params.done]
    if params.tag is not None:
        filtered = [t for t in filtered if t.get("tag", "").lower() == params.tag.lower()]
    if params.priority is not None:
        filtered = [t for t in filtered if t.get("priority") == params.priority]
    if params.overdue:
        filtered = [t for t in filtered if _is_overdue(t)]
    if params.search:
        q = params.search.lower()
        filtered = [
            t for t in filtered
            if q in t.get("text", "").lower() or q in (t.get("tag") or "").lower()
        ]

    if not filtered:
        return "No todos found matching the given filters."

    open_count = sum(1 for t in filtered if not t.get("done"))
    done_count = sum(1 for t in filtered if t.get("done"))
    overdue_count = sum(1 for t in filtered if _is_overdue(t))

    lines = [
        f"Found {len(filtered)} todos \u2014 {open_count} open, {done_count} done, {overdue_count} overdue",
        "Use the `#` number to refer to an item in follow-up commands.",
        "",
    ]
    for index, t in enumerate(filtered, start=1):
        lines.append(_format_todo(t, reference=index))
        lines.append("")

    return "\n".join(lines).strip()


@mcp.tool(
    name="todo_add",
    annotations={
        "title": "Add Todo",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": False,
        "openWorldHint": False,
    },
)
async def todo_add(params: AddTodoInput) -> str:
    """Use this when the user asks to add a task, reminder, or note to their list.

    Creates a new open todo and saves it. Use optional fields for tag, priority,
    and due date when the user provides them. Do not use this for editing an
    existing todo.
    """
    async with _lock:
        todos = await asyncio.to_thread(_read_sync)
        todo = {
            "id": _next_id(todos),
            "text": params.text,
            "done": False,
            "tag": params.tag,
            "priority": params.priority,
            "due": params.due,
            "created": date.today().isoformat(),
        }
        todos.insert(0, todo)
        await asyncio.to_thread(_write_sync, todos)

    reference = _reference_for_todo(todo, todos)
    return f"Added todo:\n{_format_todo(todo, reference=reference)}"


@mcp.tool(
    name="todo_update",
    annotations={
        "title": "Update Todo",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def todo_update(params: UpdateTodoInput) -> str:
    """Use this when the user wants to edit an existing todo.

    Change text, mark done or undone, adjust priority or tag, or change the due
    date. Only provided fields are changed; omitted fields stay as-is. To clear
    the due date, pass `due=""`.
    """
    async with _lock:
        todos = await asyncio.to_thread(_read_sync)
        todo = _resolve_todo_reference(params.id, todos)
        if todo is None:
            return (
                f"Error: Todo reference {params.id} not found. "
                "Use todo_list to get the current # references."
            )

        if params.text is not None:
            todo["text"] = params.text
        if params.done is not None:
            todo["done"] = params.done
        if params.tag is not None:
            todo["tag"] = params.tag
        if params.priority is not None:
            todo["priority"] = params.priority
        if params.due is not None:
            todo["due"] = params.due if params.due else None
        await asyncio.to_thread(_write_sync, todos)

    reference = _reference_for_todo(todo, todos)
    return f"Updated todo:\n{_format_todo(todo, reference=reference)}"


@mcp.tool(
    name="todo_complete",
    annotations={
        "title": "Complete Todo",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def todo_complete(id: int) -> str:
    """Use this when the user says a todo is finished or should be marked done.

    Shortcut for `todo_update` with `done=true`. Use `todo_list` first if you
    need to find the correct `#` reference.
    """
    async with _lock:
        todos = await asyncio.to_thread(_read_sync)
        todo = _resolve_todo_reference(id, todos)
        if todo is None:
            return f"Error: Todo reference {id} not found."
        todo["done"] = True
        await asyncio.to_thread(_write_sync, todos)

    return f"Completed todo: {todo['text']}"


@mcp.tool(
    name="todo_delete",
    annotations={
        "title": "Delete Todo",
        "readOnlyHint": False,
        "destructiveHint": True,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def todo_delete(params: DeleteTodoInput) -> str:
    """Use this only when the user explicitly wants a todo removed permanently.

    This cannot be undone. Prefer `todo_complete` if the user wants history or
    just wants to mark work as finished.
    """
    async with _lock:
        todos = await asyncio.to_thread(_read_sync)
        todo = _resolve_todo_reference(params.id, todos)
        if todo is None:
            return f"Error: Todo reference {params.id} not found."
        deleted_text = todo["text"]
        todos = [t for t in todos if t["id"] != todo["id"]]
        await asyncio.to_thread(_write_sync, todos)

    return f"Deleted todo: {deleted_text}"


@mcp.tool(
    name="todo_stats",
    annotations={
        "title": "Todo Stats",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def todo_stats() -> str:
    """Use this when the user wants a summary of workload, priorities, or overdue items.

    Returns counts by status and tag plus overdue and high-priority summaries.
    """
    async with _lock:
        todos = await asyncio.to_thread(_read_sync)

    if not todos:
        return "No todos yet."

    total = len(todos)
    open_items = [t for t in todos if not t.get("done")]
    done_items = [t for t in todos if t.get("done")]
    overdue = [t for t in open_items if _is_overdue(t)]
    high = [t for t in open_items if t.get("priority") == "high"]

    tags: dict[str, int] = {}
    for t in open_items:
        tag = t.get("tag") or "untagged"
        tags[tag] = tags.get(tag, 0) + 1

    lines = [
        f"Total: {total}  |  Open: {len(open_items)}  |  Done: {len(done_items)}",
        f"High priority: {len(high)}  |  Overdue: {len(overdue)}",
        "",
        "Open by tag:",
    ]
    for tag, count in sorted(tags.items(), key=lambda x: -x[1]):
        lines.append(f"  {tag}: {count}")

    if overdue:
        lines.append("\nOverdue items:")
        for t in overdue:
            reference = _reference_for_todo(t, todos)
            ref_label = f"#{reference}" if reference is not None else "#?"
            lines.append(f"  {ref_label} {t['text']} (due {t['due']})")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    from starlette.routing import Route
    from starlette.responses import PlainTextResponse
    import uvicorn

    app = mcp.streamable_http_app()
    app.add_middleware(BearerAuthMiddleware)
    app.routes.append(Route("/health", lambda r: PlainTextResponse("ok")))

    uvicorn.run(app, host="0.0.0.0", port=PORT)
