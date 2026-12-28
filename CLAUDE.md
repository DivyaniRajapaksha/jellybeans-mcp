# Jellybeans MCP

Read-only MCP server (stdio) that gives Claude analytics over the Jellybeans play-area MongoDB database.
Setup, tools and privacy rules are in README.md.

## Hard rule: never write to the database

The database is the live business system of record. This server and anything you run must only read it.

- Allowed: `find`, `find_one`, `count_documents`, `distinct`, `aggregate` (without `$out` / `$merge`),
  and `client.admin.command("ping")`.
- Forbidden, in code and in commands you run: `insert_*`, `update_*`, `replace_one`, `delete_*`,
  `find_one_and_*`, `bulk_write`, `drop*`, `create_index*` / `create_collection`, `rename`, `$out`, `$merge`,
  write `command(...)`s, and the tools `mongoimport` / `mongorestore` / `mongofiles`.
- Do not write throwaway scripts (`python -c`, `mongosh --eval`) that connect to the database to "fix" or
  "clean up" data. If data looks wrong, report it and let the user decide.
- If a task seems to need a write, stop and ask the user. Do not look for a workaround.

This is enforced in three places; don't weaken any of them:
1. `.claude/hooks/block_db_writes.py`: a PreToolUse hook that blocks edits and shell commands containing
   write operations. If it blocks you, change your approach; never edit the hook or settings to get past it.
2. `tests/test_readonly.py`: fails if any file in `src/` calls a write method.
3. The MongoDB user should have Atlas's built-in `read` role only (checked by the user in Atlas).

## Other conventions

- Money is stored as integer LKR cents; convert with `lkr()` only at the output boundary.
- Dates are business-local (Asia/Colombo) calendar days; use `resolve_period()` / `utc_range()`.
- Never return phone numbers, emails or customer notes; read fields through explicit projections.
- Logging goes to stderr only; never `print()` (stdout carries the stdio protocol).
- Wrap every tool in `@instrumented` and annotate it `READ_ONLY`.

## Commands

```powershell
uv run pytest                       # unit + live read-only integration tests
uv run pytest tests/test_readonly.py   # the write guard only (no database needed)
uv run ruff check . ; uv run ruff format --check . ; uv run mypy src
```

To add a new tool, use the `add-readonly-tool` skill. To audit for writes, use `readonly-audit`.
