---
name: add-readonly-tool
description: Add a new analytics tool to the Jellybeans MCP server that only reads MongoDB. Use when asked to add, create or extend an MCP tool, report or metric in src/jellybeans_mcp/tools/.
---

# Add a read-only tool

The database is the live business system. A new tool may only read it. If the feature
needs to write anything (save a report, mark records, fix data), stop and ask the user.

## 1. Pick the module

Put the tool in the module that owns its main collection:

| Module | Covers |
|---|---|
| `tools/revenue.py` | revenue, sales and cashier analytics (bills) |
| `tools/performance.py` | monthly and yearly performance across bills, sessions and customers |
| `tools/visits.py` | visits, occupancy and packages (playsessions) |
| `tools/customers.py` | customers (no contact details) |
| `tools/operations.py` | settings, catalogue, audit trail, exceptions |

A new module must define `register(mcp)` and be added to the loop in `tools/__init__.py`.

## 2. Define the output model first

The Pydantic return model is the allowlist of what reaches the LLM. Add only fields the
answer needs. Never add phone numbers, emails, notes or raw ObjectIds.
Give non-obvious fields a `Field(description=...)`.

## 3. Write the tool in the existing pattern

```python
@mcp.tool(title="Human title", annotations=READ_ONLY)
@instrumented
async def get_something(ctx: Context, start_date: StartDate = None, end_date: EndDate = None) -> SomethingStats:
    """One-line description the LLM sees when choosing the tool."""
    app = get_app(ctx)
    period, rng = resolve_period(app, start_date, end_date)
    rows = await app.aggregate(
        "playsessions",
        [{"$match": valid_sessions(rng)}, {"$group": {...}}],
    )
    return SomethingStats(period=period, ...)
```

Always keep both decorators, in that order: `@mcp.tool(..., annotations=READ_ONLY)` and then `@instrumented`.

## 4. Read rules

- **Allowed calls:** `find`, `find_one`, `count_documents`, `distinct` and `app.aggregate`. Prefer `app.aggregate`, because it sets `maxTimeMS`.
- **No write stages:** never use `$out` or `$merge`. Never call any `insert_*`, `update_*`, `delete_*`, `replace_one`, `find_one_and_*`, `bulk_write`, `drop*`, `create_*` or `rename`.
- **Projections:** `find` calls always use an explicit field list. Never fetch whole documents.
- **Limits:** cap list sizes with a `limit` parameter that has a sane maximum, and keep heavy aggregations bounded by the period.
- **Money:** amounts are integer LKR cents. Convert with `lkr()` only when building the output model.
- **Dates:** use `resolve_period()` / `utc_range()` for ranges and `local()` for timestamps returned to the LLM.
- **Free text:** pass any free text (reasons, comments) through `redact()`.
- **Common filters:** use `paid_bills(...)` and `valid_sessions(...)` so voided records are excluded the same way everywhere.

## 5. Tests and docs

1. In `tests/test_tools.py`, update the tool count (`assert len(tools) == 15`) and add a test for the new tool.
2. Run these and fix anything that fails:
   ```powershell
   uv run pytest tests/test_readonly.py
   uv run pytest
   uv run ruff check . ; uv run ruff format --check . ; uv run mypy src
   ```
3. Add the tool to the tool list in README.md.

If the PreToolUse hook blocks an edit, the code contains a write operation. Change the
approach. Do not edit the hook or `.claude/settings.json`.
