"""Deterministic checkpoint-to-working promoter for Attila's Warren modules.

Replaces fragile shell copy commands (like PowerShell ``Copy-Item -Recurse``,
which nests ``views/views`` if ``views`` already exists) with ``shutil`` so
files and subpackages are always overwritten cleanly in place.

Usage:
    python Attila/.agents/scripts/promote_checkpoint.py Attila/user_interface
    python Attila/.agents/scripts/promote_checkpoint.py Attila/calendar_integration
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

SKIP_ROOT_FILES = {"README.md"}
SKIP_DIR_NAMES = {"__pycache__", ".pytest_cache"}


def promote_module(module_dir: Path) -> list[str]:
    module_dir = module_dir.resolve()
    checkpoint_dir = module_dir / "checkpoint"
    if not checkpoint_dir.is_dir():
        raise FileNotFoundError(f"Checkpoint directory not found: {checkpoint_dir}")

    promoted: list[str] = []

    for entry in sorted(checkpoint_dir.iterdir(), key=lambda p: p.name):
        if entry.name in SKIP_DIR_NAMES:
            continue
        if entry.is_file():
            if entry.name in SKIP_ROOT_FILES:
                continue
            dest = module_dir / entry.name
            shutil.copy2(entry, dest)
            promoted.append(str(dest.relative_to(module_dir)))
        elif entry.is_dir():
            dest_dir = module_dir / entry.name
            # Clean any accidental nested self-named folder (e.g. views/views/)
            nested_bug = dest_dir / entry.name
            if nested_bug.is_dir():
                shutil.rmtree(nested_bug)

            shutil.copytree(
                entry,
                dest_dir,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
            )
            for sub in sorted(dest_dir.rglob("*")):
                if sub.is_file() and "__pycache__" not in sub.parts:
                    promoted.append(str(sub.relative_to(module_dir)))

    # Post-check: verify no accidental nested duplicate directories exist
    for entry in checkpoint_dir.iterdir():
        if entry.is_dir() and entry.name not in SKIP_DIR_NAMES:
            nested = module_dir / entry.name / entry.name
            if nested.exists():
                raise RuntimeError(f"Nested directory bug detected after promotion: {nested}")

    return promoted


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python promote_checkpoint.py <module_dir>", file=sys.stderr)
        return 2

    module_dir = Path(sys.argv[1])
    promoted = promote_module(module_dir)
    print(f"[promote_checkpoint] Promoted {len(promoted)} files into {module_dir.resolve()}:")
    for rel in promoted:
        print(f"  - {rel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
