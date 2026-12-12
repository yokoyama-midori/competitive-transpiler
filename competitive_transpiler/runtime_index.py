"""Select reachable runtime definitions before evaluating preprocessor branches."""

from __future__ import annotations

import functools
import hashlib
import json
from pathlib import Path
import re

DIRECTORY = Path(__file__).with_name('runtime')
INDEX = DIRECTORY / 'INDEX'
VERSION = 1


def fingerprint(headers: dict[str, bytes]) -> str:
    digest = hashlib.sha256((DIRECTORY / 'ORDER').read_bytes())
    for name, source in sorted(headers.items()):
        digest.update(name.encode() + b'\0' + source + b'\0')
    return digest.hexdigest()


@functools.cache
def _load():
    if not INDEX.is_file():
        return None
    index = json.loads(INDEX.read_bytes())
    headers = {p.stem: p.read_bytes() for p in DIRECTORY.glob('*.h')}
    if index['version'] != VERSION or index['sha256'] != fingerprint(headers):
        # A developer may be editing headers without regenerating the index.
        return None
    return headers, index['modules']


def prune(names: list[str], code: str) -> dict[str, str]:
    """Return replacement headers, or no replacements if the index is stale."""
    loaded = _load()
    if loaded is None:
        return {}
    headers, modules = loaded
    # Resolve references to every matching definition in the selected modules.
    # This preserves overload sets and dependent template lookups.
    live = set(re.findall(r'[A-Za-z_]\w*', code))
    edges: dict[str, set[str]] = {}
    for name in names:
        module = modules[name]
        live.update(module['roots'])
        for _, _, symbol, refs in module['definitions']:
            edges.setdefault(symbol, set()).update(refs)
    pending = list(live)
    while pending:
        for target in edges.get(pending.pop(), ()):
            if target not in live:
                live.add(target)
                pending.append(target)

    result = {}
    for name in names:
        source = headers[name]
        parts = []
        offset = 0
        for start, end, symbol, _ in modules[name]['definitions']:
            # Ranges are in source order, enclosing classes before methods.
            if symbol not in live and start >= offset:
                parts.append(source[offset:start])
                offset = end
        parts.append(source[offset:])
        result[name] = b''.join(parts).decode('utf-8')
    return result
