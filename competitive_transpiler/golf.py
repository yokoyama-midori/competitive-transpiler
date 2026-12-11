"""Compact C++ output: shorten owned symbols, minimize whitespace, and
macro-compress repeated token patterns.

Ownership comes from the generator, not from guessing declarations. The code
generator marks every owned name with a SymbolTable sentinel (see
symbols.py); the scanner turns those into symbol-reference tokens. Plain
identifiers -- runtime names, standard-library and system names -- are never
renamed as symbols: their external spellings stay intact, which keeps a
generated member that happens to share a spelling with an external member
(such as a user attribute ``tv_sec`` next to ``timespec.tv_sec``) safe.
Plain identifiers can still be shortened soundly through object-like
macros: the preprocessor expands an alias back to the exact original
token at every use site, so no ownership analysis is needed for them.

Pipeline: scan to tokens, assign short names to owned symbols (the safe
baseline), greedily macroize repeated token patterns accepting only merges
whose exact rendered byte delta is positive, inline macros that later
placements made unprofitable, reallocate alias names by actual reference
counts, and keep the smallest rendered candidate (never larger than the
baseline). Token emission inserts a space exactly when concatenating two
rendered spellings would re-lex to different tokens, so literal and
identifier boundaries (including inside macro bodies) are preserved.
"""

from __future__ import annotations

import heapq
import re
from collections import Counter
from itertools import count, product


KEYWORDS = frozenset("""
alignas alignof and and_eq asm auto bitand bitor bool break case catch char char8_t char16_t char32_t
class compl concept const consteval constexpr constinit const_cast continue co_await co_return co_yield
decltype default delete do double dynamic_cast else enum explicit export extern false float for friend
goto if inline int long mutable namespace new noexcept not not_eq nullptr operator or or_eq private
protected public register reinterpret_cast requires return short signed sizeof static static_assert
override final import module reflexpr atomic_cancel atomic_commit atomic_noexcept synchronized
static_cast struct switch template this thread_local throw true try typedef typeid typename union
unsigned using virtual void volatile wchar_t while xor xor_eq
""".split())

# One-token macro candidates are every plain identifier/keyword token of
# length at least 2 (see _plan). An object-like alias expands back to the
# exact original token at each use site, so this needs no ownership
# analysis; the planner's exact byte evaluation decides which candidates
# are actually profitable.

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# Preprocessing-number: a digit (or .digit) followed by digits, letters,
# underscores, dots and digit separators, with an exponent sign permitted
# after e/E/p/P. Covering the full pp-number grammar matters: splitting a
# hex float such as 0x1.8p3 into pieces would let macro replacement change
# its meaning.
_NUMBER_RE = re.compile(r"(?:[0-9]|\.[0-9])(?:[eEpP][+-]|[0-9A-Za-z_.]|'[0-9A-Za-z_])*")
_STRING_RE = re.compile(r'(?:u8|L|u|U)?"(?:\\.|[^"\\\n])*"')
_CHAR_RE = re.compile(r"(?:u8|L|u|U)?'(?:\\.|[^'\\\n])+'")
_RAW_RE = re.compile(r'(?:u8|L|u|U)?R"([^()\\\s]{0,16})\((.*?)\)\1"', re.S)
_PUNCT_RE = re.compile(r"<<=|>>=|<=>|->\*|\.\.\.|::|->|\+\+|--|<<|>>|<=|>=|==|!=|&&|\|\|"
                       r"|\+=|-=|\*=|/=|%=|&=|\|=|\^=|\.\*|[{}()\[\]<>+\-*/%&|^!~=?:;,.#]")
_SENTINEL_RE = re.compile(r"\x01S([0-9]+)\x02([^\x03]*)\x03")

# Token: (kind, key). Kinds: sym (key is a symbol id), ident, keyword, number,
# string, char, punct (key is the spelling), directive (key is the whole
# line), macro (key is a macro id; only inside the planner).
Tok = tuple[str, object]


def _scan(code: str) -> tuple[list[Tok], dict[int, str]]:
    """Tokenize the generated C++ subset. Anything outside the subset is an
    error rather than being silently dropped."""
    code = code.replace("\\\r\n", "").replace("\\\n", "")  # translation phase 2
    toks: list[Tok] = []
    sym_readable: dict[int, str] = {}
    i, n = 0, len(code)
    line_start = True
    while i < n:
        c = code[i]
        if c in " \t\r":
            i += 1
            continue
        if c == "\n":
            line_start = True
            i += 1
            continue
        m = _SENTINEL_RE.match(code, i) if c == "\x01" else None
        if m:
            sid = int(m.group(1))
            sym_readable.setdefault(sid, m.group(2))
            toks.append(("sym", sid))
            i = m.end()
            line_start = False
            continue
        if c == "/" and code.startswith("//", i):
            j = code.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and code.startswith("/*", i):
            j = code.find("*/", i + 2)
            if j < 0:
                raise ValueError("unterminated block comment in generated C++")
            line_start = line_start or "\n" in code[i:j]
            i = j + 2
            continue
        if c == "#" and line_start:
            j = code.find("\n", i)
            if j < 0:
                j = n
            if "\x01" in code[i:j]:
                raise ValueError("owned symbol references in directives are unsupported")
            toks.append(("directive", code[i:j].strip()))
            i = j
            line_start = False
            continue
        # Literal forms start with a quote or an encoding-prefix letter
        # followed by a quote; other identifiers skip the literal regexes.
        m = (_RAW_RE.match(code, i) or _STRING_RE.match(code, i)) \
            if c == '"' or (c in "LuUR" and ('"' in code[i + 1:i + 4] or "'" in code[i + 1:i + 4])) else None
        if m:
            if "\x01" in m.group():
                raise ValueError("owned symbol references in literals are unsupported")
            text = m.group()
            suffix = _IDENT_RE.match(code, m.end())
            if suffix:  # user-defined-literal suffix belongs to the token
                text += suffix.group()
                i = suffix.end()
            else:
                i = m.end()
            toks.append(("string", text))
            line_start = False
            continue
        if c.isdigit() or (c == "." and i + 1 < n and code[i + 1].isdigit()):
            m = _NUMBER_RE.match(code, i)
            if m:
                toks.append(("number", m.group()))
                i = m.end()
                line_start = False
                continue
        m = _CHAR_RE.match(code, i) if c == "'" or c in "LuU" else None
        if m:
            if "\x01" in m.group():
                raise ValueError("owned symbol references in literals are unsupported")
            text = m.group()
            suffix = _IDENT_RE.match(code, m.end())
            if suffix:
                text += suffix.group()
                i = suffix.end()
            else:
                i = m.end()
            toks.append(("char", text))
            line_start = False
            continue
        m = _IDENT_RE.match(code, i)
        if m:
            text = m.group()
            toks.append(("keyword" if text in KEYWORDS else "ident", text))
            i = m.end()
            line_start = False
            continue
        m = _PUNCT_RE.match(code, i)
        if m:
            toks.append(("punct", m.group()))
            i = m.end()
            line_start = False
            continue
        raise ValueError(f"unsupported character {c!r} in generated C++ at offset {i}")
    # INT64_C(x) becomes a functional cast through int64_t: the macro call
    # expands to a long-long literal, whose overloads are ambiguous in
    # promote mode, and the type name shortens further as a one-token macro.
    out: list[Tok] = []
    for idx, tok in enumerate(toks):
        if tok == ("ident", "INT64_C") and idx + 1 < len(toks) and toks[idx + 1] == ("punct", "("):
            out.append(("ident", "int64_t"))
        else:
            out.append(tok)
    return out, sym_readable


_DEFINE_FUNC_RE = re.compile(r"#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\(")
_ALL_CAPS_RE = re.compile(r"[A-Z][A-Z0-9_]*")


def _frozen_spans(toks: list[Tok]) -> set[int]:
    """Indices excluded from macro compression: __attribute__((...)) and
    [[...]] spans (contextual spellings), and whole function-like macro
    calls. Macro arguments are delimited by parentheses and commas before
    expansion, so hiding those delimiters inside an alias would change the
    call; the name through its balanced closing parenthesis stays frozen.
    Defined function-like macros are frozen by name, and ALL_CAPS calls are
    frozen conservatively as likely external macros (S_ISREG and kin)."""
    macro_names = {m.group(1) for tok in toks if tok[0] == "directive"
                   for m in [_DEFINE_FUNC_RE.match(str(tok[1]).lstrip())] if m}
    frozen: set[int] = set()
    i = 0
    while i < len(toks):
        if toks[i][0] == "ident" and i + 1 < len(toks) and toks[i + 1] == ("punct", "(") \
                and (str(toks[i][1]) in macro_names or _ALL_CAPS_RE.fullmatch(str(toks[i][1]))):
            depth, j = 0, i + 1
            while j < len(toks):
                if toks[j] == ("punct", "("):
                    depth += 1
                elif toks[j] == ("punct", ")"):
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            frozen.update(range(i, min(j + 1, len(toks))))
            i = j + 1
            continue
        if toks[i] == ("ident", "__attribute__") and i + 2 < len(toks) \
                and toks[i + 1] == ("punct", "(") and toks[i + 2] == ("punct", "("):
            depth, j = 0, i + 1
            while j < len(toks):
                if toks[j] == ("punct", "("):
                    depth += 1
                elif toks[j] == ("punct", ")"):
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            frozen.update(range(i + 1, min(j + 1, len(toks))))
            i = j + 1
            continue
        if toks[i] == ("punct", "[") and i + 1 < len(toks) and toks[i + 1] == ("punct", "["):
            depth, j = 0, i
            while j < len(toks):
                if toks[j] == ("punct", "["):
                    depth += 1
                elif toks[j] == ("punct", "]"):
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            frozen.update(range(i, min(j + 1, len(toks))))
            i = j + 1
            continue
        i += 1
    return frozen


# --- emission spacing ------------------------------------------------------
# A space is required iff concatenating the two rendered spellings re-lexes
# to something other than the same two tokens. The fragment scanner models
# literal suffixes (a string directly followed by identifier characters is
# one user-defined-literal token), encoding prefixes, and comment formation.

_FRAG_STRING_RE = re.compile(r'(?:u8|L|u|U)?"(?:\\.|[^"\\\n])*"[A-Za-z_][A-Za-z0-9_]*')
_FRAG_CHAR_RE = re.compile(r"(?:u8|L|u|U)?'(?:\\.|[^'\\\n])+'[A-Za-z_][A-Za-z0-9_]*")
_FRAG_RAW_RE = re.compile(r'(?:u8|L|u|U)?R"([^()\\\s]{0,16})\((.*?)\)\1"[A-Za-z_][A-Za-z0-9_]*', re.S)


def _fragment_spellings(s: str) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(s):
        if s.startswith("//", i) or s.startswith("/*", i):
            return ["\x00comment"]
        m = _FRAG_RAW_RE.match(s, i) or _RAW_RE.match(s, i) or _FRAG_STRING_RE.match(s, i) or _FRAG_CHAR_RE.match(s, i) \
            or _STRING_RE.match(s, i) or _CHAR_RE.match(s, i) \
            or _NUMBER_RE.match(s, i) or _IDENT_RE.match(s, i) or _PUNCT_RE.match(s, i)
        if not m:
            return [s]
        out.append(m.group())
        i = m.end()
    return out


_WORDLIKE = frozenset({"ident", "keyword", "sym", "macro"})


def _space_fast(a: str, ka: str, b: str, kb: str) -> bool | None:
    """Decide the separator between two token spellings from their kinds.

    Returns None when the pair needs the exact re-lexing check: literals on
    either side (suffix and encoding-prefix merging), punctuation pairs
    (maximal-munch merging and comment formation), and number boundaries
    involving '.' or a digit separator.
    """
    if ka in ("string", "char") or kb in ("string", "char"):
        return None
    if ka in _WORDLIKE:
        return kb in _WORDLIKE or kb == "number"
    if ka == "number":
        if kb in _WORDLIKE or kb == "number":
            return True
        if kb == "punct":
            if b[0] == "." or b[0] == "'":
                return None
            return a[-1] in "eEpP" and b[0] in "+-"
        return None
    if ka == "punct":
        if kb == "number":
            return a == "."
        if kb in _WORDLIKE:
            return False
        return None
    return None


# Kind codes for the planner's separator table: 0 directive, 1 wordlike
# (ident/keyword/sym/macro), 2 number, 3 punct, 4 string/char.
_KIND_CODE = {"directive": 0, "ident": 1, "keyword": 1, "sym": 1, "macro": 1,
              "number": 2, "punct": 3, "string": 4, "char": 4}


def _sep_codes(a: str, ca: int, b: str, cb: int) -> int | None:
    """Separator (1/0) between spellings from kind codes, or None when the
    exact re-lexing check must decide (see _space_fast)."""
    if ca == 1:
        if cb == 4:
            return None
        return 1 if cb == 1 or cb == 2 else 0
    if ca == 2:
        if cb == 1 or cb == 2:
            return 1
        if cb == 3:
            if b[0] in ".'":
                return None
            return 1 if a[-1] in "eEpP" and b[0] in "+-" else 0
        return None
    if ca == 3:
        if cb == 2:
            return 1 if a == "." else 0
        if cb == 1:
            return 0
        return None
    return None


def _needs_space(a: str, b: str, cache: dict[tuple[str, str], bool]) -> bool:
    """Whether a separator is required between spellings a and b, optionally
    decided directly from the token kinds when they are known."""
    return _needs_space_k(a, b, cache, None, None)


def _needs_space_k(a: str, b: str, cache: dict[tuple[str, str], bool],
                   ka: str | None, kb: str | None) -> bool:
    if ka is not None and kb is not None:
        fast = _space_fast(a, ka, b, kb)
        if fast is not None:
            return fast
    key = (a, b)
    hit = cache.get(key)
    if hit is None:
        hit = _fragment_spellings(a + b) != [a, b]
        cache[key] = hit
    return hit


def _spelling(tok: Tok, sym_names: dict[int, str], macro_names: dict[int, str]) -> str:
    kind, key = tok
    if kind == "sym":
        return sym_names[key]  # type: ignore[index]
    if kind == "macro":
        return macro_names[key]  # type: ignore[index]
    return key  # type: ignore[return-value]


def _render_inline(body: list[Tok], sym_names: dict[int, str], macro_names: dict[int, str],
                   cache: dict[tuple[str, str], bool]) -> str:
    s = ""
    prev: str | None = None
    prev_kind = ""
    for tok in body:
        sp = _spelling(tok, sym_names, macro_names)
        if prev is not None and _needs_space_k(prev, sp, cache, prev_kind, tok[0]):
            s += " "
        s += sp
        prev = sp
        prev_kind = tok[0]
    return s


def _render(toks: list[Tok], sym_names: dict[int, str], macro_names: dict[int, str],
            defs: list[tuple[int, list[Tok]]], cache: dict[tuple[str, str], bool]) -> str:
    out: list[str] = []
    defs_text = "".join(f"#define {macro_names[mid]} "
                        f"{_render_inline(body, sym_names, macro_names, cache)}\n"
                        for mid, body in defs)
    inserted = not defs
    depth = 0
    prev: str | None = None
    prev_kind = ""
    for tok in toks:
        if tok[0] == "directive":
            if out and not out[-1].endswith("\n"):
                out.append("\n")
            out.append(str(tok[1]) + "\n")
            text = str(tok[1]).lstrip()
            if text.startswith(("#if", "#ifdef", "#ifndef")):
                depth += 1
            elif text.startswith("#endif"):
                depth = max(0, depth - 1)
            prev = None
            prev_kind = ""
            continue
        if not inserted and depth == 0:
            # Definitions go after the leading #include directives so system
            # headers are parsed before the aliases take effect.
            out.append(defs_text)
            inserted = True
            prev = None
            prev_kind = ""
        sp = _spelling(tok, sym_names, macro_names)
        if prev is not None and _needs_space_k(prev, sp, cache, prev_kind, tok[0]):
            out.append(" ")
        out.append(sp)
        prev = sp
        prev_kind = tok[0]
    if not inserted:
        out.append(defs_text)
    text = "".join(out)
    return text if text.endswith("\n") or not text else text + "\n"


# --- alias name pool ---------------------------------------------------------

_FIRST = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
_REST = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"


def _name_pool():
    length = 1
    while True:
        for picked in product(_FIRST, *([_REST] * (length - 1))):
            yield "".join(picked)
        length += 1


class _Pool:
    """Short names in increasing length order, skipping excluded spellings."""

    def __init__(self, excluded: set[str]) -> None:
        self._gen = (name for name in _name_pool()
                     if name not in excluded and name not in KEYWORDS and "__" not in name)
        self._buffer: list[str] = []
        self._index = 0
        self._peeked: str | None = None

    def _ensure(self, index: int) -> None:
        while len(self._buffer) <= index:
            self._buffer.append(next(self._gen))

    def peek_name(self) -> str:
        if self._peeked is None:
            self._ensure(self._index)
            self._peeked = self._buffer[self._index]
        return self._peeked

    def peek_len(self) -> int:
        return len(self.peek_name().encode())

    def fresh(self) -> str:
        name = self.peek_name()
        self._peeked = None
        self._index += 1
        return name


# --- macro planner -----------------------------------------------------------

def _plan(toks: list[Tok], frozen: set[int], sym_names: dict[int, str], pool: _Pool,
          cache: dict[tuple[str, str], bool]) -> tuple[list[Tok], list[tuple[int, list[Tok]]], dict[int, str]]:
    """Hierarchical pair compression with exact acceptance.

    Candidates are ranked by estimate, but a merge is committed only when
    simulating its actual non-overlapping replacement (boundary spacing and
    the definition line included) shrinks the rendered output. Macro bodies
    may reference earlier macros, forming longer patterns hierarchically; the
    dependency graph is acyclic by construction. A cleanup pass then inlines
    any macro whose removal (now that later merges absorbed its uses) exact-
    renders smaller. Directives are barriers: no replacement crosses them.
    """
    n = len(toks)
    if n < 2:
        return toks, [], {}
    kind = [t[0] for t in toks]
    kc = [_KIND_CODE[t[0]] for t in toks]
    key: list[object] = [t[1] for t in toks]
    prv = [i - 1 for i in range(n)]
    nxt = [i + 1 if i + 1 < n else -1 for i in range(n)]
    alive = bytearray(b"\x01" * n)
    frozen_arr = bytearray(n)
    for i in frozen:
        frozen_arr[i] = 1

    macro_names: dict[int, str] = {}
    spell_cache: dict[tuple[str, object], str] = {}

    def spell_tok(tok: Tok) -> str:
        hit = spell_cache.get(tok)
        if hit is None:
            hit = _spelling(tok, sym_names, macro_names)
            spell_cache[tok] = hit
        return hit

    # Per-node rendered spelling, kept in sync wherever a node is created
    # or converted, so boundary accounting is a list lookup.
    node_spell: list[str] = [spell_tok(t) for t in toks]

    def spell_node(i: int) -> str:
        return node_spell[i]

    len_cache: dict[str, int] = {}

    def tok_len(tok: Tok) -> int:
        sp = spell_tok(tok)
        hit = len_cache.get(sp)
        if hit is None:
            hit = len(sp.encode())
            len_cache[sp] = hit
        return hit

    def sep(a: str, b: str, ka: str | None = None, kb: str | None = None) -> int:
        return 1 if _needs_space_k(a, b, cache, ka, kb) else 0

    def sep_nodes(x: int, y: int) -> int:
        if x < 0 or y < 0 or kc[x] == 0 or kc[y] == 0:
            return 0
        hit = _sep_codes(node_spell[x], kc[x], node_spell[y], kc[y])
        if hit is None:
            return sep(node_spell[x], node_spell[y])
        return hit

    occ: dict[tuple[Tok, Tok], set[int]] = {}
    occ1: dict[str, set[int]] = {}
    macro_occ: dict[int, set[int]] = {}
    # Occurrence-set versions let stale heap entries be skipped without an
    # exact evaluation: an entry is only exact-checked when the occurrence
    # set it was pushed for is unchanged.
    occ_version: dict[tuple[Tok, Tok], int] = {}
    occ1_version: dict[str, int] = {}

    def pattern_of(l: int, r: int) -> tuple[Tok, Tok]:
        return ((kind[l], key[l]), (kind[r], key[r]))

    def add_occ(left: int, right: int) -> None:
        if kind[left] != "directive" and kind[right] != "directive" \
                and not frozen_arr[left] and not frozen_arr[right]:
            pat = pattern_of(left, right)
            positions = occ.setdefault(pat, set())
            if left not in positions:
                positions.add(left)
                occ_version[pat] = occ_version.get(pat, 0) + 1

    def drop_occ(pat: tuple[Tok, Tok], left: int) -> None:
        positions = occ.get(pat)
        if positions and left in positions:
            positions.discard(left)
            occ_version[pat] = occ_version.get(pat, 0) + 1

    for i in range(n - 1):
        add_occ(i, i + 1)
    for i in range(n):
        if kind[i] in ("ident", "keyword") and not frozen_arr[i] and len(str(key[i])) >= 2:
            occ1.setdefault(str(key[i]), set()).add(i)

    def live_pair_positions(pattern: tuple[Tok, Tok]) -> list[int]:
        out = []
        for l in occ.get(pattern, ()):
            r = nxt[l] if alive[l] else -1
            if r >= 0 and alive[r] and (kind[l], key[l]) == pattern[0] and (kind[r], key[r]) == pattern[1]:
                out.append(l)
        out.sort()
        return out

    def boundary_delta(repl: dict[int, str], pairs: list[tuple[int, int]]) -> int:
        """Separator byte change at the boundaries touched by `pairs`, where
        the nodes in `repl` render as the given alias spelling afterwards."""
        bounds: set[tuple[int, int]] = set()
        for l, r in pairs:
            if prv[l] >= 0:
                bounds.add((prv[l], l))
            if nxt[r] >= 0:
                bounds.add((r, nxt[r]))
        total = 0
        for x, y in bounds:
            if kc[x] == 0 or kc[y] == 0:
                continue
            old = _sep_codes(node_spell[x], kc[x], node_spell[y], kc[y])
            if old is None:
                old = sep(node_spell[x], node_spell[y])
            na = repl.get(x, node_spell[x])
            nb = repl.get(y, node_spell[y])
            new = _sep_codes(na, 1 if x in repl else kc[x], nb, 1 if y in repl else kc[y])
            if new is None:
                new = sep(na, nb)
            total += old - new
        return total

    def select_pair(pattern: tuple[Tok, Tok]) -> list[tuple[int, int]]:
        """Non-overlapping occurrences, greedy left-to-right by node index:
        exactly the set the application step replaces."""
        positions = live_pair_positions(pattern)
        used: set[int] = set()
        selected: list[tuple[int, int]] = []
        for l in positions:
            r = nxt[l]
            if l in used or r in used:
                continue
            selected.append((l, r))
            used.add(l)
            used.add(r)
        return selected

    def exact_pair(pattern: tuple[Tok, Tok], alias: str, selected: list[tuple[int, int]]) -> int:
        if not selected:
            return -1 << 60
        sa, sb = spell_tok(pattern[0]), spell_tok(pattern[1])
        ka, kb = pattern[0][0], pattern[1][0]
        body = sa + (" " if _needs_space_k(sa, sb, cache, ka, kb) else "") + sb
        defcost = len(f"#define {alias} {body}\n".encode())
        sep_ab = _sep_codes(sa, _KIND_CODE[ka], sb, _KIND_CODE[kb])
        per = tok_len(pattern[0]) + tok_len(pattern[1]) + (sep(sa, sb) if sep_ab is None else sep_ab) - len(alias.encode())
        # Boundary separators can swing the total by at most 2 bytes per
        # replaced occurrence. Outside the gray zone the sign is already
        # decided, so the detailed accounting is only needed there.
        base = len(selected) * per - defcost
        if base + 2 * len(selected) <= 0 or base - 2 * len(selected) > 0:
            return base
        repl: dict[int, str] = {}
        for l, r in selected:
            repl[l] = alias
            repl[r] = alias
        return base + boundary_delta(repl, selected)

    def live_one_nodes(word: str) -> list[int]:
        return sorted(i for i in occ1.get(word, ())
                      if alive[i] and key[i] == word and kind[i] in ("ident", "keyword"))

    def exact_one(word: str, alias: str, nodes: list[int]) -> int:
        if not nodes:
            return -1 << 60
        defcost = len(f"#define {alias} {word}\n".encode())
        base = len(nodes) * (len(word.encode()) - len(alias.encode())) - defcost
        if base + 2 * len(nodes) <= 0 or base - 2 * len(nodes) > 0:
            return base
        repl = {i: alias for i in nodes}
        return base + boundary_delta(repl, [(i, i) for i in nodes])

    def estimate_pair(pattern: tuple[Tok, Tok], left: int) -> int:
        r = nxt[left]
        alias_len = pool.peek_len()
        body_len = tok_len(pattern[0]) + tok_len(pattern[1]) + sep_nodes(left, r)
        per = body_len - alias_len
        return len(occ.get(pattern, ())) * per - (alias_len + body_len + 10)

    def estimate_one(word: str) -> int:
        alias_len = pool.peek_len()
        return len(occ1.get(word, ())) * (len(word.encode()) - alias_len) \
            - (alias_len + len(word.encode()) + 10)

    heap: list[tuple[int, int, int, object]] = []
    seq_counter = count()

    def push_pair(pattern: tuple[Tok, Tok]) -> None:
        positions = occ.get(pattern)
        if not positions:
            return
        left = next(iter(positions))
        r = nxt[left] if alive[left] else -1
        if r < 0 or not alive[r] or (kind[left], key[left]) != pattern[0] or (kind[r], key[r]) != pattern[1]:
            return
        s = estimate_pair(pattern, left)
        if s > 0:
            heapq.heappush(heap, (-s, next(seq_counter), 1, (pattern, occ_version.get(pattern, 0))))

    def push_one(word: str) -> None:
        if not live_one_nodes(word):
            return
        s = estimate_one(word)
        if s > 0:
            heapq.heappush(heap, (-s, next(seq_counter), 0, (word, occ1_version.get(word, 0))))

    for pattern in list(occ):
        push_pair(pattern)
    for word in list(occ1):
        push_one(word)

    defs: dict[int, list[Tok]] = {}
    merges = 0
    while heap and merges < 3000:
        _, _, tag, entry = heapq.heappop(heap)
        if tag == 0:
            word, ver = entry  # type: ignore[misc]
            if occ1_version.get(word, 0) != ver:
                push_one(word)
                continue
            nodes = live_one_nodes(word)
            if exact_one(word, pool.peek_name(), nodes) <= 0:
                continue
            alias = pool.fresh()
            mid = len(defs)
            sample = nodes[0]
            defs[mid] = [(kind[sample], word)]
            macro_names[mid] = alias
            spell_cache[("macro", mid)] = alias
            occ1[word] = set()
            occ1_version[word] = occ1_version.get(word, 0) + 1
            for node in nodes:
                p, q = prv[node], nxt[node]
                if p >= 0 and kind[p] != "directive":
                    drop_occ(pattern_of(p, node), p)
                if q >= 0 and kind[q] != "directive":
                    drop_occ(pattern_of(node, q), node)
                kind[node] = "macro"
                kc[node] = 1
                key[node] = mid
                node_spell[node] = alias
                macro_occ.setdefault(mid, set()).add(node)
                if p >= 0 and kind[p] != "directive":
                    add_occ(p, node)
                    push_pair(pattern_of(p, node))
                if q >= 0 and kind[q] != "directive":
                    add_occ(node, q)
                    push_pair(pattern_of(node, q))
            merges += 1
            continue
        pattern, ver = entry  # type: ignore[misc]
        if occ_version.get(pattern, 0) != ver:
            push_pair(pattern)
            continue
        selected = select_pair(pattern)
        if exact_pair(pattern, pool.peek_name(), selected) <= 0:
            continue
        alias = pool.fresh()
        mid = len(defs)
        defs[mid] = [pattern[0], pattern[1]]  # type: ignore[index]
        macro_names[mid] = alias
        spell_cache[("macro", mid)] = alias
        for l, r0 in selected:
            if not alive[l]:
                continue
            r = nxt[l]
            if r != r0:
                continue
            if r < 0 or not alive[r] or (kind[l], key[l]) != pattern[0] or (kind[r], key[r]) != pattern[1]:  # type: ignore[index]
                continue
            if kind[l] in ("ident", "keyword") and key[l] in occ1:
                if l in occ1[str(key[l])]:
                    occ1[str(key[l])].discard(l)
                    occ1_version[str(key[l])] = occ1_version.get(str(key[l]), 0) + 1
            if kind[r] in ("ident", "keyword") and key[r] in occ1:
                if r in occ1[str(key[r])]:
                    occ1[str(key[r])].discard(r)
                    occ1_version[str(key[r])] = occ1_version.get(str(key[r]), 0) + 1
            m = len(kind)
            kind.append("macro")
            kc.append(1)
            key.append(mid)
            prv.append(prv[l])
            nxt.append(nxt[r])
            alive.append(1)
            frozen_arr.append(0)
            node_spell.append(alias)
            macro_occ.setdefault(mid, set()).add(m)
            p, q = prv[l], nxt[r]
            if p >= 0:
                nxt[p] = m
            if q >= 0:
                prv[q] = m
            alive[l] = alive[r] = 0
            if p >= 0 and kind[p] != "directive":
                drop_occ(pattern_of(p, l), p)
                add_occ(p, m)
                push_pair(pattern_of(p, m))
            if q >= 0 and kind[q] != "directive":
                drop_occ(pattern_of(r, q), r)
                add_occ(m, q)
                push_pair(pattern_of(m, q))
        occ.pop(pattern, None)  # type: ignore[arg-type]
        merges += 1

    # Cleanup: inline any macro whose removal now renders smaller (later
    # merges may have absorbed most of its uses into bigger patterns).
    def render_body(body: list[Tok]) -> str:
        return _render_inline(body, sym_names, macro_names, cache)

    # Referrer index (macro -> bodies using it) and rendered-body cache, so
    # cleanup does not rescan every definition for every macro.
    body_text_cache: dict[int, str] = {}
    referrers: dict[int, set[int]] = {}
    for other, obody in defs.items():
        for tok in obody:
            if tok[0] == "macro":
                referrers.setdefault(int(tok[1]), set()).add(other)

    def render_body_cached(mid: int) -> str:
        text = body_text_cache.get(mid)
        if text is None:
            text = render_body(defs[mid])
            body_text_cache[mid] = text
        return text

    for mid in sorted(defs, reverse=True):
        if mid not in defs:
            continue
        body = defs[mid]
        alias = macro_names[mid]
        nodes = sorted(i for i in macro_occ.get(mid, ()) if alive[i] and kind[i] == "macro" and key[i] == mid)
        body_text = render_body_cached(mid)
        delta = -len(f"#define {alias} {body_text}\n".encode())
        delta += len(nodes) * (len(body_text.encode()) - len(alias.encode()))
        if nodes:
            first_sp = spell_tok(body[0])
            last_sp = spell_tok(body[-1])
            node_set = set(nodes)
            bounds: set[tuple[int, int]] = set()
            for node in nodes:
                if prv[node] >= 0:
                    bounds.add((prv[node], node))
                if nxt[node] >= 0:
                    bounds.add((node, nxt[node]))
            for x, y in bounds:
                if kc[x] == 0 or kc[y] == 0:
                    continue
                ax = last_sp if x in node_set else node_spell[x]
                ay = first_sp if y in node_set else node_spell[y]
                new_sep = _sep_codes(ax, _KIND_CODE[body[-1][0]] if x in node_set else kc[x],
                                     ay, _KIND_CODE[body[0][0]] if y in node_set else kc[y])
                delta += (sep(ax, ay) if new_sep is None else new_sep) - sep_nodes(x, y)
        expanded_bodies: dict[int, list[Tok]] = {}
        for other in sorted(referrers.get(mid, ())):
            if other == mid or other not in defs:
                continue
            obody = defs[other]
            if ("macro", mid) not in obody:
                continue
            new_body: list[Tok] = []
            for tok in obody:
                if tok == ("macro", mid):
                    new_body.extend(body)
                else:
                    new_body.append(tok)
            expanded_bodies[other] = new_body
            delta += len(render_body(new_body).encode()) - len(render_body_cached(other).encode())
        if delta >= 0:
            continue
        for node in nodes:
            p, q = prv[node], nxt[node]
            first_new = -1
            last_new = -1
            for tok in body:
                m = len(kind)
                kind.append(tok[0])
                kc.append(_KIND_CODE[tok[0]])
                key.append(tok[1])
                prv.append(p if first_new < 0 else last_new)
                nxt.append(q)
                alive.append(1)
                frozen_arr.append(0)
                node_spell.append(spell_tok(tok))
                if first_new < 0:
                    first_new = m
                if last_new >= 0:
                    nxt[last_new] = m
                last_new = m
                if tok[0] == "macro":
                    macro_occ.setdefault(int(tok[1]), set()).add(m)
            if p >= 0:
                nxt[p] = first_new
            if q >= 0:
                prv[q] = last_new
            alive[node] = 0
            macro_occ.get(mid, set()).discard(node)
        for other, new_body in expanded_bodies.items():
            for tok in defs[other]:
                if tok[0] == "macro":
                    referrers.get(int(tok[1]), set()).discard(other)
            defs[other] = new_body
            for tok in new_body:
                if tok[0] == "macro":
                    referrers.setdefault(int(tok[1]), set()).add(other)
            body_text_cache.pop(other, None)
        del defs[mid]
        body_text_cache.pop(mid, None)
        macro_occ.pop(mid, None)

    head = next(i for i in range(len(kind)) if alive[i] and prv[i] == -1)
    flat: list[Tok] = []
    cur = head
    while cur >= 0:
        flat.append((kind[cur], key[cur]))
        cur = nxt[cur]
    retained = [(mid, defs[mid]) for mid in sorted(defs)]
    return flat, retained, macro_names


def _ref_counts(flat: list[Tok], defs: list[tuple[int, list[Tok]]]) -> tuple[Counter, Counter]:
    """Reference counts for symbols and macros over the program plus all
    retained macro definitions."""
    sym_count: Counter = Counter()
    macro_count: Counter = Counter()
    for kind, key in flat:
        if kind == "sym":
            sym_count[key] += 1
        elif kind == "macro":
            macro_count[key] += 1
    for _, body in defs:
        for kind, key in body:
            if kind == "sym":
                sym_count[key] += 1
            elif kind == "macro":
                macro_count[key] += 1
    return sym_count, macro_count


def _joint_names(sym_count: Counter, macro_count: Counter,
                 excluded: set[str]) -> tuple[dict[int, str], dict[int, str]]:
    """Assign fresh pool names to every counted symbol and macro.

    Units are ordered by reference count and take pool names in length
    order, which minimizes sum(count * name_byte_length) for the available
    pool lengths. No unit keeps a previous or readable spelling: a
    low-count symbol may lengthen so that a high-count macro can take a
    one-character name, because only the total byte count matters.
    """
    units = [(-count, 0, int(sid)) for sid, count in sym_count.items()]
    units += [(-count, 1, int(mid)) for mid, count in macro_count.items()]
    units.sort()
    pool = _Pool(excluded)
    sym_names: dict[int, str] = {}
    macro_names: dict[int, str] = {}
    for _, which, uid in units:
        if which == 0:
            sym_names[uid] = pool.fresh()
        else:
            macro_names[uid] = pool.fresh()
    return sym_names, macro_names


def _inline_macros(flat: list[Tok], defs: list[tuple[int, list[Tok]]],
                   drop: set[int]) -> tuple[list[Tok], list[tuple[int, list[Tok]]]]:
    """Token lists with every macro in `drop` expanded everywhere and their
    definitions removed.

    Macro bodies only reference earlier macro ids, so expanding in
    increasing id order needs neither recursion nor a reference cycle.
    Returns the inputs unchanged when a forward reference or an expansion
    size cap is hit (the caller then keeps its current candidate).
    """
    bodies = dict(defs)
    expanded: dict[int, list[Tok]] = {}
    for mid in sorted(drop):
        out: list[Tok] = []
        for tok in bodies[mid]:
            if tok[0] == "macro" and int(tok[1]) in drop:
                src = expanded.get(int(tok[1]))
                if src is None:
                    return flat, defs
                out.extend(src)
            else:
                out.append(tok)
        if len(out) > 8192:
            return flat, defs
        expanded[mid] = out

    def expand_toks(toks: list[Tok]) -> list[Tok]:
        out: list[Tok] = []
        for tok in toks:
            if tok[0] == "macro" and int(tok[1]) in drop:
                out.extend(expanded[int(tok[1])])
            else:
                out.append(tok)
        return out

    new_flat = expand_toks(flat)
    if len(new_flat) > 3 * len(flat) + 8192:
        return flat, defs
    new_defs = [(mid, expand_toks(body)) for mid, body in defs if mid not in drop]
    return new_flat, new_defs


def _macros_allowed(toks: list[Tok]) -> bool:
    """Whether alias definitions can be placed safely.

    Definitions are emitted unconditionally just before the first
    non-directive token. That point must be at conditional depth 0 (code
    inside a leading #if would otherwise use aliases that are not yet
    defined when the branch is taken), and every later #include must repeat
    a header already included unconditionally before that point (a header
    first included later would be parsed with the aliases active)."""
    depth = 0
    seen: set[str] = set()
    idx = 0
    while idx < len(toks) and toks[idx][0] == "directive":
        text = str(toks[idx][1]).lstrip()
        if text.startswith(("#if", "#ifdef", "#ifndef")):
            depth += 1
        elif text.startswith("#endif"):
            depth = max(0, depth - 1)
        elif depth == 0 and text.startswith("#include"):
            seen.add(text[len("#include"):].strip())
        idx += 1
    if depth != 0 or idx >= len(toks):
        return False
    for tok in toks[idx:]:
        if tok[0] != "directive":
            continue
        text = str(tok[1]).lstrip()
        if text.startswith("#include") and text[len("#include"):].strip() not in seen:
            return False
    return True


def golf_text(code: str) -> str:
    """Minify generated C++ text for size (see the module docstring).

    The input is the generated subset described in the module docstring.
    When its directive layout makes alias placement unsafe (see
    _macros_allowed), only the safe baseline (symbol renaming plus
    whitespace minimization) is produced."""
    toks, sym_readable = _scan(code)
    frozen = _frozen_spans(toks)
    cache: dict[tuple[str, str], bool] = {}
    # Only spellings that stay plain in the output are reserved: keywords,
    # main, plain identifiers (external and fixed names), and identifiers
    # inside directives. Owned symbols take fresh pool names jointly with
    # macros (see _joint_names); their readable spellings are not reserved.
    excluded: set[str] = set(KEYWORDS) | {"main"}
    for kind, key in toks:
        if kind in ("ident", "keyword"):
            excluded.add(str(key))
        elif kind == "directive":
            excluded.update(_IDENT_RE.findall(str(key)))
    sym_counts0: Counter = Counter(key for kind, key in toks if kind == "sym")
    prov_sym, _ = _joint_names(sym_counts0, Counter(), excluded)
    baseline = _render(toks, prov_sym, {}, [], cache)
    best = baseline
    best_bytes = len(baseline.encode())
    if _macros_allowed(toks):
        # Provisional symbol names are reserved while planning so macro
        # aliases cannot collide with them; final names are allocated
        # jointly over symbols and macros below.
        plan_pool = _Pool(excluded | set(prov_sym.values()))
        flat, defs, macro_names = _plan(toks, frozen, prov_sym, plan_pool, cache)
    else:
        flat, defs, macro_names = toks, [], {}
    if defs:
        cur_flat, cur_defs = flat, defs
        cur_sym, cur_macro = dict(prov_sym), dict(macro_names)
        cur_text = _render(cur_flat, cur_sym, cur_macro, cur_defs, cache)
        if len(cur_text.encode()) < best_bytes:
            best, best_bytes = cur_text, len(cur_text.encode())
        for _ in range(2):
            sym_count, macro_count = _ref_counts(cur_flat, cur_defs)
            joint_sym, joint_macro = _joint_names(sym_count, macro_count, excluded)
            full_sym = dict(prov_sym)
            full_sym.update(joint_sym)
            text = _render(cur_flat, full_sym, joint_macro, cur_defs, cache)
            if len(text.encode()) < len(cur_text.encode()):
                cur_sym, cur_macro, cur_text = full_sym, joint_macro, text
                if len(text.encode()) < best_bytes:
                    best, best_bytes = text, len(text.encode())
            # Macro names changed length, so a macro that was profitable
            # under provisional names may now lose bytes. Estimate the
            # saving of inlining each macro under the current names, inline
            # the losing batch, and keep it only if the render improves.
            drop: list[int] = []
            for mid, body in cur_defs:
                alias = cur_macro[mid]
                body_len = len(_render_inline(body, cur_sym, cur_macro, cache).encode())
                uses = macro_count.get(mid, 0)
                defcost = len(f"#define {alias} ".encode()) + body_len + 1
                if defcost - (body_len - len(alias.encode())) * uses > 0:
                    drop.append(mid)
            if not drop:
                break
            new_flat, new_defs = _inline_macros(cur_flat, cur_defs, set(drop))
            if new_flat is cur_flat or not new_defs:
                break
            sym_count2, macro_count2 = _ref_counts(new_flat, new_defs)
            joint_sym2, joint_macro2 = _joint_names(sym_count2, macro_count2, excluded)
            full_sym2 = dict(prov_sym)
            full_sym2.update(joint_sym2)
            text2 = _render(new_flat, full_sym2, joint_macro2, new_defs, cache)
            if len(text2.encode()) >= len(cur_text.encode()):
                break
            cur_flat, cur_defs = new_flat, new_defs
            cur_sym, cur_macro, cur_text = full_sym2, joint_macro2, text2
            if len(text2.encode()) < best_bytes:
                best, best_bytes = text2, len(text2.encode())
    return best
