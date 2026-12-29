"""Select reachable runtime definitions before evaluating preprocessor branches."""

from __future__ import annotations

import functools
import hashlib
import json
from pathlib import Path

from .cpp_tokens import runtime_tag

DIRECTORY = Path(__file__).with_name("runtime")
INDEX = DIRECTORY / "INDEX"
VERSION = 6


def fingerprint(headers: dict[str, bytes]) -> str:
    digest = hashlib.sha256((DIRECTORY / "ORDER").read_bytes())
    for name, source in sorted(headers.items()):
        digest.update(name.encode() + b"\0" + source + b"\0")
    return digest.hexdigest()


@functools.cache
def _load():
    if not INDEX.is_file():
        return None
    index = json.loads(INDEX.read_bytes())
    headers = {p.stem: p.read_bytes() for p in DIRECTORY.glob("*.h")}
    if index["version"] != VERSION or index["sha256"] != fingerprint(headers):
        # A developer may be editing headers without regenerating the index.
        return None
    return headers, index["modules"]


def prune(
    names: list[str], roots: set[str], known: dict[str, bool], *, annotate: bool
) -> dict[str, str]:
    """Return replacement headers, or no replacements if the index is stale."""
    loaded = _load()
    if loaded is None:
        return {}
    headers, modules = loaded
    # Resolve references to every matching definition in the selected modules.
    # This preserves overload sets and dependent template lookups.
    live = roots.copy()
    edges: dict[str, set[str]] = {}
    for name in names:
        module = modules[name]
        live.update(module["roots"])
        # Guarded overloads disappear in bundled_text. Do not keep their
        # dependencies alive via another overload with the same spelling.
        omitted = {
            start
            for macro, starts in module.get("omissions", {}).items()
            if known.get(macro)
            for start in starts
        }
        for start, _, symbol, refs in module["definitions"]:
            if start in omitted:
                continue
            edges.setdefault(symbol, set()).update(refs)
    pending = list(live)
    while pending:
        for target in edges.get(pending.pop(), ()):
            if target not in live:
                live.add(target)
                pending.append(target)

    def render(source: bytes, module: dict) -> str:
        parts: list[bytes] = []
        offset = 0
        groups = module["exports"] if annotate else {}
        exports = iter(
            sorted(
                (end, runtime_tag(ns))
                for ns, ends in groups.items()
                for end in ends
            )
        )
        item = next(exports, None)

        def keep(start: int, end: int) -> None:
            nonlocal item
            while item is not None and item[0] <= end:
                position, tag = item
                if position > start:
                    parts.extend((source[start:position], tag))
                    start = position
                item = next(exports, None)
            parts.append(source[start:end])

        for start, end, symbol, _ in module["definitions"]:
            # Ranges are in source order, enclosing classes before methods.
            if symbol not in live and start >= offset:
                keep(offset, start)
                offset = end
        keep(offset, len(source))
        return b"".join(parts).decode("utf-8")

    return {name: render(headers[name], modules[name]) for name in names}
