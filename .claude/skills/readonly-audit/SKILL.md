---
name: readonly-audit
description: Audit the Jellybeans MCP project to confirm nothing writes to MongoDB. Use when asked to check for write, update or delete queries, before a commit or release, or after adding tools.
---

# Read-only audit

Report findings only. Do not change code during the audit unless the user asks.

## 1. Run the guard test

```powershell
uv run pytest tests/test_readonly.py -q
```

It inspects every file in `src/` and fails on any write method, `$out` / `$merge`, or a
`.command(...)` other than ping-style read commands.

## 2. Search the whole repo

Use the Grep tool (not a shell command) over `*.py`, `*.js`, `*.ts`, `*.sh`, `*.ps1` and `*.ipynb`, excluding `.venv/`:

- Write methods: `insert_(one|many)|update_(one|many)|replace_one|delete_(one|many)|find_one_and_|find_and_modify|bulk_write`
- Schema changes: `\.drop\(|drop_(collection|database|index)|create_(index|indexes|collection)|\.rename\(`
- Aggregation writes: `\$out|\$merge`
- Raw commands: `\.command\(|run_command`. Each match must be a read-only command such as `"ping"`.
- Mongo shell style: `insertOne|insertMany|updateOne|updateMany|deleteOne|deleteMany|\.remove\(|\.save\(`

Check every match by hand. Python string methods (`str.replace`, `dict.update`) and the
audit action names in `tools/operations.py` (`"PACKAGE_UPDATED"` etc.) are not database writes.

## 3. Check the safeguards are intact

- `.claude/settings.json` still has both PreToolUse hooks (Edit|Write|MultiEdit|NotebookEdit and Bash|PowerShell) pointing at `.claude/hooks/block_db_writes.py`, with `onFailure: "block"`.
- Every `@mcp.tool` in `src/` has `annotations=READ_ONLY` and `@instrumented`.
- Remind the user to confirm in Atlas (Database Access) that the server's database user has only the built-in `read` role on this database. This can't be checked from the code.

## 4. Report

Give a short verdict (clean, or the number of problems) followed by a table:
file:line, what was found, and whether it is a real write. If anything looks like a real write, ask
the user before changing it.
