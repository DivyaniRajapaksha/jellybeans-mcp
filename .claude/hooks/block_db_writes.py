"""PreToolUse guard: stop Claude from adding or running MongoDB write operations.

Reads the hook payload (JSON) on stdin.
- Edit / Write / MultiEdit / NotebookEdit: scans the text being written to code files.
- Bash / PowerShell: scans the command, plus any project .py/.js script it runs.
Exit 0 = allow. Exit 2 = block; stderr is shown to Claude as the reason.
"""

import json
import re
import sys
from pathlib import Path

# MongoDB write operations, in PyMongo (snake_case) and mongosh/Node (camelCase) spelling.
WRITE_PATTERNS = [
    r"\b(insert|update|replace|delete)_?(one|many)\s*\(",
    r"\bfind_?one_?and_?(update|replace|delete)\s*\(",
    r"\bfind_?and_?modify\s*\(",
    r"\bbulk_?write\s*\(",
    r"\b(drop|drop_?(collection|database|index|indexes|search_?index))\s*\(",
    r"\bcreate_?(collection|index|indexes|search_?index|search_?indexes|view)\s*\(",
    r"\brename(_?collection)?\s*\(",
    r"\$out\b",
    r"\$merge\b",
    # Raw database commands that write, e.g. db.command("delete", ...) or db.runCommand({insert: ...})
    r"\b(command|run_?command)\s*\(\s*[\"'{]?\s*[\"']?(insert|update|delete|drop|findAndModify|createIndexes|create)\b",
]
# Legacy/mongosh-only methods. Too common in plain Python (dict.update, list.remove), so shell-only.
SHELL_ONLY_PATTERNS = [r"\.(insert|update|remove|save)\s*\("]
# Programs that only exist to write data into MongoDB.
WRITE_TOOLS = re.compile(r"\b(mongoimport|mongorestore|mongofiles)\b", re.I)
# A shell command is only checked when it can reach the database.
DB_CONTEXT = re.compile(r"\b(mongosh|mongo|pymongo|mongodb|python3?|py|uv|node|deno|bun)\b", re.I)

CODE_SUFFIXES = {".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".ps1", ".ipynb"}
# Files that must list the patterns themselves.
EXEMPT = (".claude/hooks/", "tests/test_readonly.py")

WRITE_RE = re.compile("|".join(WRITE_PATTERNS), re.I)
SHELL_RE = re.compile("|".join(WRITE_PATTERNS + SHELL_ONLY_PATTERNS), re.I)

HOW_TO = (
    "This project is read-only against MongoDB (see CLAUDE.md). Use find/find_one/count_documents/"
    "aggregate without $out/$merge. If a write is genuinely needed, stop and ask the user to do it themselves."
)


def block(reason: str) -> None:
    print(f"BLOCKED: {reason}\n{HOW_TO}", file=sys.stderr)
    sys.exit(2)


def first_match(regex: re.Pattern[str], text: str) -> str | None:
    m = regex.search(text)
    return m.group(0) if m else None


def check_edit(tool_input: dict) -> None:
    path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
    norm = path.replace("\\", "/")
    if Path(norm).suffix.lower() not in CODE_SUFFIXES or any(e in norm for e in EXEMPT):
        return
    texts = [tool_input.get("content"), tool_input.get("new_string"), tool_input.get("new_source")]
    texts += [e.get("new_string") for e in tool_input.get("edits") or [] if isinstance(e, dict)]
    for text in filter(None, texts):
        if hit := first_match(WRITE_RE, text):
            block(f"'{hit.strip()}' is a MongoDB write operation (in {Path(norm).name}).")


def check_shell(command: str, cwd: str) -> None:
    if hit := first_match(WRITE_TOOLS, command):
        block(f"'{hit}' writes data into MongoDB.")
    if not DB_CONTEXT.search(command):
        return
    if hit := first_match(SHELL_RE, command):
        block(f"the command contains the MongoDB write operation '{hit.strip()}'.")
    # Scan scripts the command runs, e.g. `uv run python scripts/fix.py`.
    for token in re.findall(r"[\w./\\:-]+\.(?:py|js|mjs|cjs|ts)\b", command):
        script = Path(token) if Path(token).is_absolute() else Path(cwd) / token
        if script.is_file() and not any(e in script.as_posix() for e in EXEMPT):
            text = script.read_text(encoding="utf-8", errors="ignore")
            if hit := first_match(WRITE_RE, text):
                block(f"{token} contains the MongoDB write operation '{hit.strip()}'.")


def main() -> None:
    payload = json.load(sys.stdin)
    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}
    if tool in {"Edit", "Write", "MultiEdit", "NotebookEdit"}:
        check_edit(tool_input)
    elif tool in {"Bash", "PowerShell"}:
        check_shell(str(tool_input.get("command", "")), payload.get("cwd") or ".")
    sys.exit(0)


if __name__ == "__main__":
    main()
