"""Compact C++ output: shorten owned symbols, minimize whitespace, and
macro-compress repeated token patterns.

Ownership comes from the generator, not from guessing declarations. The code
generator marks every owned name with a SymbolTable sentinel (see
symbols.py); the scanner turns those into symbol-reference tokens. Plain
identifiers -- runtime names, standard-library and system names -- are never
renamed as symbols: their external spellings stay intact, which keeps a
generated member that happens to share a spelling with an external member
(such as a user attribute ``tv_sec`` next to ``timespec.tv_sec``) safe.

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

# Typedef names from system headers; shortened through macros like keywords.
MACRO_TYPES = ("int64_t", "uint64_t", "int32_t", "uint32_t", "int16_t", "uint16_t",
               "int8_t", "uint8_t", "size_t", "ssize_t", "ptrdiff_t")

# Single tokens eligible for one-token macros during compression planning.
_ONE_TOKEN_WORDS = KEYWORDS | frozenset(MACRO_TYPES) | {"std"}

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
        m = _SENTINEL_RE.match(code, i)
        if m:
            sid = int(m.group(1))
            sym_readable.setdefault(sid, m.group(2))
            toks.append(("sym", sid))
            i = m.end()
            line_start = False
            continue
        if code.startswith("//", i):
            j = code.find("\n", i)
            i = n if j < 0 else j
            continue
        if code.startswith("/*", i):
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
        m = _RAW_RE.match(code, i) or _STRING_RE.match(code, i)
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
        m = _CHAR_RE.match(code, i)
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


def _needs_space(a: str, b: str, cache: dict[tuple[str, str], bool]) -> bool:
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
    for tok in body:
        sp = _spelling(tok, sym_names, macro_names)
        if prev is not None and _needs_space(prev, sp, cache):
            s += " "
        s += sp
        prev = sp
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
            continue
        if not inserted and depth == 0:
            # Definitions go after the leading #include directives so system
            # headers are parsed before the aliases take effect.
            out.append(defs_text)
            inserted = True
            prev = None
        sp = _spelling(tok, sym_names, macro_names)
        if prev is not None and _needs_space(prev, sp, cache):
            out.append(" ")
        out.append(sp)
        prev = sp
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

    def _ensure(self, index: int) -> None:
        while len(self._buffer) <= index:
            self._buffer.append(next(self._gen))

    def peek_name(self) -> str:
        self._ensure(self._index)
        return self._buffer[self._index]

    def fresh(self) -> str:
        self._ensure(self._index)
        name = self._buffer[self._index]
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

    def tok_len(tok: Tok) -> int:
        return len(spell_tok(tok).encode())

    def sep(a: str, b: str) -> int:
        hit = cache.get((a, b))
        if hit is None:
            hit = _fragment_spellings(a + b) != [a, b]
            cache[(a, b)] = hit
        return 1 if hit else 0

    def sep_nodes(x: int, y: int) -> int:
        if x < 0 or y < 0 or kind[x] == "directive" or kind[y] == "directive":
            return 0
        return sep(spell_node(x), spell_node(y))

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
        if kind[i] in ("ident", "keyword") and key[i] in _ONE_TOKEN_WORDS and not frozen_arr[i]:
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
            if kind[x] == "directive" or kind[y] == "directive":
                continue
            total += sep_nodes(x, y) - sep(repl.get(x, spell_node(x)), repl.get(y, spell_node(y)))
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
        body = sa + (" " if _needs_space(sa, sb, cache) else "") + sb
        defcost = len(f"#define {alias} {body}\n".encode())
        per = tok_len(pattern[0]) + tok_len(pattern[1]) + sep(sa, sb) - len(alias.encode())
        # Boundary separators can swing the total by at most 2 bytes per
        # replaced occurrence; skip the detailed accounting when even the
        # optimistic bound cannot pay for the definition.
        if len(selected) * per - defcost + 2 * len(selected) <= 0:
            return len(selected) * per - defcost
        repl: dict[int, str] = {}
        for l, r in selected:
            repl[l] = alias
            repl[r] = alias
        return len(selected) * per - defcost + boundary_delta(repl, selected)

    def live_one_nodes(word: str) -> list[int]:
        return sorted(i for i in occ1.get(word, ())
                      if alive[i] and key[i] == word and kind[i] in ("ident", "keyword"))

    def exact_one(word: str, alias: str, nodes: list[int]) -> int:
        if not nodes:
            return -1 << 60
        defcost = len(f"#define {alias} {word}\n".encode())
        if len(nodes) * (len(word.encode()) - len(alias.encode())) - defcost + 2 * len(nodes) <= 0:
            return len(nodes) * (len(word.encode()) - len(alias.encode())) - defcost
        repl = {i: alias for i in nodes}
        return len(nodes) * (len(word.encode()) - len(alias.encode())) - defcost \
            + boundary_delta(repl, [(i, i) for i in nodes])

    def estimate_pair(pattern: tuple[Tok, Tok], left: int) -> int:
        r = nxt[left]
        alias_len = len(pool.peek_name().encode())
        body_len = tok_len(pattern[0]) + tok_len(pattern[1]) + sep_nodes(left, r)
        per = body_len - alias_len
        return len(occ.get(pattern, ())) * per - (alias_len + body_len + 10)

    def estimate_one(word: str) -> int:
        alias_len = len(pool.peek_name().encode())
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
                if kind[x] == "directive" or kind[y] == "directive":
                    continue
                ax = last_sp if x in node_set else spell_node(x)
                ay = first_sp if y in node_set else spell_node(y)
                delta += sep(ax, ay) - sep_nodes(x, y)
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


def _reallocate(flat: list[Tok], defs: list[tuple[int, list[Tok]]],
                sym_names: dict[int, str], macro_names: dict[int, str],
                sym_readable: dict[int, str], excluded: set[str]) -> tuple[dict[int, str], dict[int, str]]:
    """Reassign short names by total reference count (program plus retained
    macro definitions), shortest names to the heaviest contributors."""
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
    # Total size is sum(count * name_length), so the rearrangement-optimal
    # greedy order is by reference count (then longer current names first).
    units: list[tuple[int, int, int, int, str]] = []  # (-count, -len, which, id, current)
    for sid in sym_count:
        cur = sym_names.get(sid, sym_readable.get(sid, ""))  # type: ignore[arg-type]
        units.append((-sym_count[sid], -len(cur.encode()), 0, int(sid), cur))
    for mid in macro_count:
        cur = macro_names[int(mid)]
        units.append((-macro_count[mid], -len(cur.encode()), 1, int(mid), cur))
    units.sort()
    pool = _Pool(excluded)
    # Names of symbols that no longer occur anywhere keep their spelling and
    # must stay reserved, or a macro could be assigned the same alias.
    used: set[str] = set()
    counted_syms = {uid for _, _, which, uid, _ in units if which == 0}
    for sid, name in sym_names.items():
        if sid not in counted_syms:
            used.add(name)
    new_sym = dict(sym_names)
    new_macro = dict(macro_names)
    for neg_count, neg_len, which, uid, cur in units:
        if not cur:
            continue
        candidate = pool.peek_name()
        while candidate in used:
            pool.fresh()
            candidate = pool.peek_name()
        if cur not in used and len(candidate.encode()) >= len(cur.encode()):
            used.add(cur)
            continue
        pool.fresh()
        if which == 0:
            new_sym[uid] = candidate
        else:
            new_macro[uid] = candidate
        used.add(candidate)
        _ = (neg_count, neg_len)
    return new_sym, new_macro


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
    excluded: set[str] = set(KEYWORDS) | {"main"}
    # A symbol that cannot profitably be shortened keeps its readable name.
    # Reserve all such possible spellings before allocating any aliases, so
    # an earlier allocation cannot steal a later symbol's retained name.
    excluded.update(sym_readable.values())
    for kind, key in toks:
        if kind in ("ident", "keyword"):
            excluded.add(str(key))
        elif kind == "directive":
            excluded.update(_IDENT_RE.findall(str(key)))
    counts: Counter = Counter(key for kind, key in toks if kind == "sym")
    pool = _Pool(excluded)
    sym_names: dict[int, str] = {}
    order = sorted(counts, key=lambda sid: (-counts[sid], -len(sym_readable[sid].encode()), int(sid)))  # type: ignore[arg-type]
    for sid in order:
        readable = sym_readable[sid]  # type: ignore[index]
        short = pool.peek_name()
        if counts[sid] * (len(readable.encode()) - len(short.encode())) > 0:
            sym_names[sid] = pool.fresh()  # type: ignore[index]
        else:
            sym_names[sid] = readable  # type: ignore[index]
    baseline = _render(toks, sym_names, {}, [], cache)
    best = baseline
    best_bytes = len(baseline.encode())
    if _macros_allowed(toks):
        flat, defs, macro_names = _plan(toks, frozen, sym_names, pool, cache)
    else:
        flat, defs, macro_names = toks, [], {}
    if defs:
        cur_sym, cur_macro = dict(sym_names), dict(macro_names)
        cur_text = _render(flat, cur_sym, cur_macro, defs, cache)
        for _ in range(2):
            new_sym, new_macro = _reallocate(flat, defs, cur_sym, cur_macro, sym_readable, excluded)
            if new_sym == cur_sym and new_macro == cur_macro:
                break
            text = _render(flat, new_sym, new_macro, defs, cache)
            if len(text.encode()) < len(cur_text.encode()):
                cur_sym, cur_macro, cur_text = new_sym, new_macro, text
            else:
                break
        if len(cur_text.encode()) < best_bytes:
            best = cur_text
    return best
