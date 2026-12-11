"""Owned-symbol identities for generated C++ names.

The code generator builds C++ text with f-strings. To let the compact
renderer shorten generated names by identity instead of by spelling, every
owned-name emission goes through SymbolTable.ref, which embeds a short
sentinel carrying the symbol's stable id next to the readable name for that
occurrence. The normal renderer swaps each sentinel for its readable name;
the compact scanner turns it into a symbol-reference token.

The sentinel uses control characters that never occur in generated code
(user strings are octal-escaped, runtime headers are printable ASCII), so it
cannot collide with program text. The same key always yields the same id, so
declarations and uses stay consistent even when readable spellings coincide
with external names.
"""

from __future__ import annotations

import re

SENTINEL_RE = re.compile(r"\x01S([0-9]+)\x02([^\x03]*)\x03")


class SymbolTable:
    """Assigns stable ids to owned generated symbols."""

    def __init__(self) -> None:
        self._by_key: dict[object, int] = {}
        self._by_group: dict[object, int] = {}
        self._readables: list[str] = []

    def ref(self, key: object, readable: str, group: object = None) -> str:
        """Return the sentinel for `key`, registering it on first use.

        Symbols sharing a `group` (for example the members of one override
        family) share one id and therefore one compact name, while each
        occurrence keeps its own readable spelling for normal output.
        """
        sid = self._by_key.get(key)
        if sid is None:
            if group is not None and group in self._by_group:
                sid = self._by_group[group]
            else:
                sid = len(self._readables)
                self._readables.append(readable)
                if group is not None:
                    self._by_group[group] = sid
            self._by_key[key] = sid
        return f"\x01S{sid}\x02{readable}\x03"

    def readable(self, sid: int) -> str:
        return self._readables[sid]

    def render_plain(self, text: str) -> str:
        """Replace every sentinel with the readable spelling at that site."""
        return SENTINEL_RE.sub(lambda m: m.group(2), text)
