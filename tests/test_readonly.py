"""The server must never write to MongoDB: fail if any source file calls a write method."""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"

WRITE_METHODS = {
    "insert_one", "insert_many", "update_one", "update_many", "replace_one", "delete_one", "delete_many",
    "find_one_and_update", "find_one_and_replace", "find_one_and_delete", "bulk_write",
    "drop", "drop_collection", "drop_database", "drop_index", "drop_indexes", "drop_search_index",
    "create_collection", "create_index", "create_indexes", "create_search_index", "create_search_indexes",
    "rename",
}  # fmt: skip
WRITE_STAGES = {"$out", "$merge"}
READ_ONLY_COMMANDS = {"ping", "buildInfo", "serverStatus", "hello", "isMaster"}


def _violations(path: Path) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            name = node.func.attr
            if name in WRITE_METHODS:
                found.append(f"{path.name}:{node.lineno} .{name}()")
            elif name == "command":
                first = node.args[0] if node.args else None
                if not (isinstance(first, ast.Constant) and first.value in READ_ONLY_COMMANDS):
                    found.append(f"{path.name}:{node.lineno} .command() not on the read-only allowlist")
        elif isinstance(node, ast.Constant) and node.value in WRITE_STAGES:
            found.append(f"{path.name}:{node.lineno} aggregation stage {node.value}")
    return found


@pytest.mark.parametrize("path", sorted(SRC.rglob("*.py")), ids=lambda p: p.relative_to(SRC).as_posix())
def test_no_database_writes(path: Path):
    assert not _violations(path)


def test_detector_catches_writes(tmp_path: Path):
    bad = tmp_path / "bad.py"
    bad.write_text('db.x.update_one({}, {})\npipeline = [{"$merge": "y"}]\ndb.command("delete", "x")\n')
    assert len(_violations(bad)) == 3
