
from __future__ import annotations

import argparse
import ast
import fnmatch
import sys
from pathlib import Path
from typing import Iterable

DEFAULT_SCAN_DIRS = (
    "backend/app",
    "backend/tests",
    "backend/alembic",
    "backend/scripts",
)
DEFAULT_ALLOWLIST = "backend/scripts/sql_text_allowlist.txt"

class TextUsageVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.imported_text_names: set[str] = set()
        self.module_aliases: dict[str, str] = {}
        self.violations: list[tuple[int, int]] = []

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            name = alias.name
            asname = alias.asname or name.split(".")[0]
            if name == "sqlalchemy" or name.startswith("sqlalchemy."):
                self.module_aliases[asname] = name
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = node.module
        if not module:
            return
        if module.startswith("sqlalchemy"):
            for alias in node.names:
                asname = alias.asname or alias.name
                if alias.name == "text":
                    self.imported_text_names.add(asname)
                elif alias.name in {"sql", "expression", "sqlalchemy"}:
                    self.module_aliases[asname] = f"{module}.{alias.name}"
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        func = node.func
        if isinstance(func, ast.Name):
            if func.id in self.imported_text_names:
                self.violations.append((node.lineno, node.col_offset))
        elif isinstance(func, ast.Attribute) and func.attr == "text":
            base = dotted_name(func.value)
            if base:
                resolved = resolve_alias(base, self.module_aliases)
                if resolved.startswith("sqlalchemy"):
                    self.violations.append((node.lineno, node.col_offset))
        self.generic_visit(node)

def dotted_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted_name(node.value)
        if base is None:
            return None
        return f"{base}.{node.attr}"
    return None

def resolve_alias(dotted: str, aliases: dict[str, str]) -> str:
    parts = dotted.split(".")
    head = parts[0]
    if head in aliases:
        return ".".join([aliases[head], *parts[1:]])
    return dotted

def read_allowlist(path: Path) -> list[str]:
    if not path.exists():
        return []
    patterns: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        patterns.append(stripped)
    return patterns

def iter_python_files(root: Path, scan_dirs: Iterable[str]) -> Iterable[Path]:
    for scan_dir in scan_dirs:
        directory = root / scan_dir
        if not directory.exists():
            continue
        yield from directory.rglob("*.py")

def is_allowlisted(path: Path, patterns: Iterable[str], root: Path) -> bool:
    relative = path.relative_to(root).as_posix()
    return any(fnmatch.fnmatch(relative, pattern) for pattern in patterns)

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fail if sqlalchemy.text is used outside of the allowlist.",
    )
    parser.add_argument(
        "--allowlist",
        default=DEFAULT_ALLOWLIST,
        help="Path to allowlist file relative to repo root.",
    )
    parser.add_argument(
        "--paths",
        nargs="*",
        default=list(DEFAULT_SCAN_DIRS),
        help="Directories (relative to repo root) to scan.",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    allowlist_path = repo_root / args.allowlist
    allowlist_patterns = read_allowlist(allowlist_path)

    violations: list[tuple[Path, int, int]] = []
    for path in iter_python_files(repo_root, args.paths):
        if is_allowlisted(path, allowlist_patterns, repo_root):
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as exc:
            print(f"[check_sql] Failed to parse {path}: {exc}", file=sys.stderr)
            return 2
        visitor = TextUsageVisitor()
        visitor.visit(tree)
        for lineno, col in visitor.violations:
            violations.append((path, lineno, col))

    if violations:
        print(
            "[check_sql] sqlalchemy.text usage detected outside allowlist:",
            file=sys.stderr,
        )
        for path, lineno, col in violations:
            relative = path.relative_to(repo_root)
            print(f"  - {relative}:{lineno}:{col}", file=sys.stderr)
        print(
            "[check_sql] Add allowed files to backend/scripts/sql_text_allowlist.txt",
            file=sys.stderr,
        )
        return 1

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
