#!/usr/bin/env python3
"""Validate Alembic revision identifiers before migrations are applied.

Alembic's default alembic_version.version_num column is VARCHAR(32), so every
revision identifier must fit in 32 characters. This check also catches broken
revision links, duplicate identifiers, and unexpected multiple migration heads.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSIONS_DIR = ROOT / "database" / "migrations" / "versions"
MAX_REVISION_LENGTH = 32


def read_constant(tree: ast.Module, name: str):
    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
                return ast.literal_eval(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
            return ast.literal_eval(node.value)
    raise ValueError(f"Missing literal {name!r}")


def main() -> int:
    revisions: dict[str, Path] = {}
    parents: dict[str, tuple[str, ...]] = {}

    for path in sorted(VERSIONS_DIR.glob("*.py")):
        if path.name == "__init__.py":
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            revision = read_constant(tree, "revision")
            down_revision = read_constant(tree, "down_revision")
        except Exception as exc:  # noqa: BLE001 - report a concise validation failure
            print(f"[ERROR] {path.relative_to(ROOT)}: {exc}", file=sys.stderr)
            return 1

        if not isinstance(revision, str) or not revision:
            print(f"[ERROR] {path.name}: revision must be a non-empty string", file=sys.stderr)
            return 1
        if len(revision) > MAX_REVISION_LENGTH:
            print(
                f"[ERROR] {path.name}: revision {revision!r} is {len(revision)} characters; "
                f"Alembic's default version column allows {MAX_REVISION_LENGTH}.",
                file=sys.stderr,
            )
            return 1
        if revision in revisions:
            print(f"[ERROR] Duplicate revision {revision!r}: {revisions[revision]} and {path}", file=sys.stderr)
            return 1
        revisions[revision] = path

        if down_revision is None:
            parents[revision] = ()
        elif isinstance(down_revision, str):
            parents[revision] = (down_revision,)
        elif isinstance(down_revision, (tuple, list)) and all(isinstance(item, str) for item in down_revision):
            parents[revision] = tuple(down_revision)
        else:
            print(f"[ERROR] {path.name}: unsupported down_revision value {down_revision!r}", file=sys.stderr)
            return 1

    if not revisions:
        print("[ERROR] No Alembic revisions were found.", file=sys.stderr)
        return 1

    for revision, parent_revisions in parents.items():
        for parent in parent_revisions:
            if parent not in revisions:
                print(f"[ERROR] {revision!r} references missing down_revision {parent!r}", file=sys.stderr)
                return 1

    referenced = {parent for values in parents.values() for parent in values}
    heads = sorted(set(revisions) - referenced)
    if len(heads) != 1:
        print(f"[ERROR] Expected exactly one Alembic head, found {len(heads)}: {heads}", file=sys.stderr)
        return 1

    longest = max(revisions, key=len)
    print(
        f"[OK] Validated {len(revisions)} Alembic revisions; one head ({heads[0]}). "
        f"Longest revision is {len(longest)} characters ({longest}); limit is {MAX_REVISION_LENGTH}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
