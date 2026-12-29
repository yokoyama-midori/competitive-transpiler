"""Preprocessing tokens and binding information for generated C++17."""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass

Tok = tuple[str, str]
IDENT = re.compile(r"[A-Za-z_]\w*")
_PUNCT = (
    "%:%:",
    "<<=",
    ">>=",
    "->*",
    "...",
    "::",
    "->",
    "++",
    "--",
    "<<",
    ">>",
    "<=",
    ">=",
    "==",
    "!=",
    "&&",
    "||",
    "+=",
    "-=",
    "*=",
    "/=",
    "%=",
    "&=",
    "|=",
    "^=",
    ".*",
    "##",
    "<:",
    ":>",
    "<%",
    "%>",
    "%:",
)
_PREFIX = {p[:i] for p in (*_PUNCT, "//", "/*") for i in range(2, len(p) + 1)}
LITERAL_PATTERN = (
    r'(?P<string>(?:u8|u|U|L)?(?:R"(?P<delim>[^ ()\\\s]{0,16})\(.*?\)(?P=delim)"'
    r"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')(?:[A-Za-z_]\w*)?)"""
)
_TOKEN = re.compile(
    r"(?P<preproc>^[ \t]*(?:#|%:)[^\n]*)"
    r"|(?P<comment>//[^\n]*|/\*.*?\*/)|"
    + LITERAL_PATTERN
    + r"|(?P<number>\.?[0-9](?:[eEpP][+-]|[\w.]|'\w)*)"
    r"|(?P<ident>[^\W\d]\w*)"
    # In C++ <::X starts with < rather than the digraph <:.
    r"|(?P<punct><(?=::(?![:>]))|" + "|".join(map(re.escape, _PUNCT)) + r"|\S)"
    r"|(?P<ws>[^\S\n]+|\n)",
    re.M | re.S,
)

# These tags only exist while composing fragments. Generated literals escape
# control bytes. Strip the tags before lexing and bind only exact token ends.
_TAG = re.compile("\x01([a-z]+[0-9]*)\x02")


@functools.cache
def runtime_tag(namespace: str) -> bytes:
    return f"\x01rt{namespace}\x02".encode()


class Bindings:
    def __init__(self):
        self.ids: dict[tuple[str, int], int] = {}

    @staticmethod
    def tags(fragment: str) -> set[str]:
        """Binding IDs in generated fragments, before scan strips the tags."""
        return set(_TAG.findall(fragment))

    def mark(self, name: str, kind: str, key: int) -> str:
        index = self.ids.setdefault((kind, key), len(self.ids))
        return f"{name}\x01{kind}{index}\x02"


@dataclass
class Stream:
    source: str
    tokens: list[Tok]
    # Token index -> binding ID. Missing entries do not assert ownership.
    symbols: dict[int, str]
    protected: set[str]
    generated_start: int

    def append(self, other: Stream) -> None:
        self.source += "\n" + other.source
        offset = len(self.tokens)
        self.generated_start = min(
            self.generated_start, offset + other.generated_start
        )
        self.tokens.extend(other.tokens)
        self.symbols.update(
            (offset + i, symbol) for i, symbol in other.symbols.items()
        )
        self.protected.update(other.protected)

    def roots(self) -> set[str]:
        # Include unresolved identifiers for ADL, member calls and templates.
        return self.protected | {
            word
            for i, (kind, word) in enumerate(self.tokens)
            if kind == "ident"
            and (i not in self.symbols or self.symbols[i].startswith("rt"))
        }


def scan(code: str, *, generated: bool = False) -> Stream:
    ends = {}
    removed = 0

    def detach(match: re.Match) -> str:
        nonlocal removed
        ends[match.start() - removed] = match[1]
        removed += len(match[0])
        return ""

    # Work on logical lines but retain the physical spelling of directives
    # and raw literals, whose contents must survive line splicing.
    source = _TAG.sub(detach, code)
    splices = list(re.finditer(r"\\\r?\n", source))
    logical = re.sub(r"\\\r?\n", "", source) if splices else source
    tokens: list[Tok] = []
    symbols = {}
    protected = set()
    shift = splice = 0
    for match in _TOKEN.finditer(logical):
        kind, text = match.lastgroup, match[0]
        assert kind is not None  # Every token alternative is a named group.
        start = match.start() + shift
        while (
            splice < len(splices)
            and splices[splice].start() < match.end() + shift
        ):
            shift += len(splices[splice][0])
            splice += 1
        end = match.end() + shift
        if kind in ("ws", "comment"):
            continue
        if kind == "preproc":
            protected.update(IDENT.findall(text))
            text = source[start:end]
        elif (
            kind == "string" and splices and re.match(r'(?:u8|u|U|L)?R"', text)
        ):
            text = source[start:end]
        elif kind == "ident":
            binding = ends.get(end)
            if (
                generated
                and len(tokens) >= 2
                and tokens[-1][1] == "::"
                and tokens[-2][1] == "rt"
            ):
                binding = "rt0"
            if binding:
                symbols[len(tokens)] = (
                    f"{binding}:{text}" if binding.startswith("rt") else binding
                )
        tokens.append((kind, text))
    return Stream(
        source, tokens, symbols, protected, 0 if generated else len(tokens)
    )


@functools.lru_cache(maxsize=65536)
def needs_space(a: Tok, b: Tok) -> bool:
    left, x = a
    right, y = b
    if left == "ident":
        return right in ("ident", "number") or (
            right == "string"
            and (
                y[0].isalpha()
                or x in {"L", "u", "U", "R", "u8", "LR", "uR", "UR", "u8R"}
            )
        )
    if left == "string":
        return right in ("ident", "number") or (
            right == "string" and y[0].isalpha()
        )
    if left == "number":
        return (
            right in ("ident", "number", "string")
            or y.startswith(".")
            or (x[-1] in "eEpP" and y[0] in "+-")
        )
    return x + y[0] in _PREFIX or (x == "." and right == "number")
