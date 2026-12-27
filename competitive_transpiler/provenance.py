"""Provenance and options recorded in the header of generated C++."""

from __future__ import annotations

import re
from importlib import import_module
from pathlib import Path

REPO_URL = "https://github.com/yokoyama-midori/competitive-transpiler"

_PACKAGE_DIR = Path(__file__).resolve().parent
_SHORT_COMMIT = re.compile(r"[0-9a-f]{7,40}")
_commit: str | None = None


def commit() -> str:
    """Return the 7-character short commit hash of the transpiler, or "unknown".

    A distributed package has no git repository, so build information embedded in the
    package (written by tools/build_site.py) is preferred.  Any failure while looking
    up the commit must not affect conversion, so it is reported as "unknown".
    """
    global _commit
    if _commit is None:
        _commit = _embedded_commit() or _git_commit() or "unknown"
    return _commit


def header(
    bigint: bool = False,
    bounds_check: bool = False,
    compact: bool = False,
) -> str:
    """Return the header that names the transpiler version and the enabled options."""
    sha = commit()
    source = REPO_URL if sha == "unknown" else f"{REPO_URL}/tree/{sha}"
    lines = [
        "// Transpiled from Python to C++ by Competitive Transpiler.",
        f"// {source}",
    ]
    options = [
        flag
        for flag, enabled in (
            ("--bigint", bigint),
            ("--bounds-check", bounds_check),
            ("--compact", compact),
        )
        if enabled
    ]
    if options:
        lines.append(f"// Options: {' '.join(options)}")
    return "\n".join(lines) + "\n"


def _normalize_commit(value: object) -> str | None:
    """Return the first 7 characters of a hexadecimal commit hash, or None."""
    if not isinstance(value, str):
        return None
    sha = value.strip()
    return sha[:7] if _SHORT_COMMIT.fullmatch(sha) else None


def _embedded_commit() -> str | None:
    try:
        value = import_module("._build_info", __package__).COMMIT
    except Exception:
        # The module is absent from source checkouts, and a broken generated module
        # must not break conversion.
        return None
    return _normalize_commit(value)


def _git_commit() -> str | None:
    try:
        import subprocess
    except ImportError:
        return None
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short=7", "HEAD"],
            # Resolve the repository from the package location, not from the caller's
            # working directory.
            cwd=_PACKAGE_DIR.parent,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return _normalize_commit(result.stdout)
