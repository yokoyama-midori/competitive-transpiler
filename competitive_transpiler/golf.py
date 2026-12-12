"""Minify generated C++ (--compact): strip comments and whitespace, shorten
keywords with macros, and rename identifiers.

The input is code produced by this transpiler (bundled runtime included).
Direct renaming requires binding information. Macro aliases can still
compress tokens that must retain their original spelling after expansion.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from itertools import product

from .cpp_tokens import Stream, Tok, needs_space as _needs_space, scan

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

# Identifier spellings that must never be directly renamed
# (INT64_C is rewritten by pattern instead; main is the entry point).
NEVER_RENAME = {"main", "INT64_C", "stdin", "stdout", "stderr"}

# C/POSIX library names called unqualified in the runtime (their declarations
# live in system headers, so renaming a use would break the reference).
POSIX_NAMES = frozenset("""
abs access acos asin atan atan2 ceil cos cosh exp fabs floor fmod frexp getcontext
getcwd getenv ioctl isatty ldexp log log10 makecontext mmap modf munmap open pipe pow
read remove rename rmdir setenv signal sin sinh sqrt stat swapcontext tan tanh trunc
unlink unsetenv write close fileno fstat lseek dup dup2 fork execv execve execl waitpid
getpid usleep fseek ftell rewind fread fwrite fflush fprintf snprintf malloc calloc
realloc free abort atexit rand srand div labs atof atol atoi strtod strtol strtoul
strtoll strtoull puts feof ferror clearerr isnan isinf isfinite ilogb erf erfc tgamma lgamma
sigset_t stack_t mode_t off_t pid_t time_t clock_t ucontext_t environ optind optarg opterr optopt
j0 j1 jn y0 y1 yn
""".split())

# Member names of standard-library types. Renaming these spellings would break
# calls on std objects (e.g. push_back on std::vector), so they stay as they are
# even where our own types use the same member name.
STD_MEMBERS = frozenset("""
append assign at back begin capacity cbegin cend clear compare contains copy count
c_str data emplace emplace_back emplace_front empty end equal_range erase find find_first_not_of
find_first_of find_last_not_of find_last_of first front get get_deleter has_value holds_alternative
index insert key_eq length lower_bound mapped_type max_size not_eof off_type pop_back pop_front
pos_type ptr ec push_back push_front rbegin release rend replace reserve reset second
shrink_to_fit size starts_with ends_with state_type substr swap to_int_type int_type
upper_bound value value_or valueless_by_exception visit eof generate seed discard param
param_type result_type pointer reference const_reference difference_type iterator_category
first_argument second_argument allocate deallocate construct destroy address min max eq lt
test flip all any none set to_ulong to_ullong to_string _Find_first _Find_next
""".split())

def _int64c(toks: list[Tok]) -> list[Tok]:
    """Rewrite the INT64_C macro name to the type name int64_t (the macro
    expansion that follows shortens it further, and a functional cast avoids
    the long-long literal overload ambiguity in promote mode)."""
    return [("ident", "int64_t") if tok == ("ident", "INT64_C") else tok for tok in toks]


def _attribute_spellings(toks: list[Tok]) -> set[str]:
    """Identifier spellings inside attribute specifiers (__attribute__((...))
    and [[...]]). Attribute names are contextual identifiers with external
    meaning (target, always_inline, noreturn, ...), so they are never renamed."""
    out: set[str] = set()
    i = 0
    while i < len(toks):
        if toks[i][1] == "__attribute__" and i + 2 < len(toks) and toks[i + 1][1] == "(" and toks[i + 2][1] == "(":
            depth = 0
            j = i + 1
            while j < len(toks):
                if toks[j][1] == "(":
                    depth += 1
                elif toks[j][1] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                elif toks[j][0] == "ident":
                    out.add(toks[j][1])
                j += 1
            i = j
        elif toks[i][1] == "[" and i + 1 < len(toks) and toks[i + 1][1] == "[":
            depth = 0
            j = i
            while j < len(toks):
                if toks[j][1] == "[":
                    depth += 1
                elif toks[j][1] == "]":
                    depth -= 1
                    if depth == 0:
                        break
                elif toks[j][0] == "ident":
                    out.add(toks[j][1])
                j += 1
            i = j
        i += 1
    return out


_FIRST = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_"
_REST = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"


def _name_pool():
    length = 1
    while True:
        for picked in product(_FIRST, *([_REST] * (length - 1))):
            yield "".join(picked)
        length += 1


class _Pool:
    """Short names in increasing length order, skipping unusable spellings."""

    def __init__(self, spellings: set[str], excluded: set[str]) -> None:
        self._gen = (name for name in _name_pool()
                     if name not in spellings and name not in KEYWORDS and name not in excluded)
        self._buffer: list[str] = []
        self._index = 0
        self._peeked_len: int | None = None

    def _ensure(self, index: int) -> None:
        while len(self._buffer) <= index:
            self._buffer.append(next(self._gen))

    def fresh(self) -> str:
        self._ensure(self._index)
        name = self._buffer[self._index]
        self._index += 1
        self._peeked_len = None
        return name

    def peek_len(self) -> int:
        if self._peeked_len is None:
            self._ensure(self._index)
            self._peeked_len = len(self._buffer[self._index])
        return self._peeked_len


@dataclass(frozen=True, slots=True)
class Alias:
    """A distinct identifier without a C++ spelling, estimated at two bytes."""
    symbol: str
    original: str


def direct_rename(stream: Stream) -> list[Tok | Alias]:
    """Replace entire bindings or none of their occurrences, independent of frequency."""
    tokens = stream.tokens
    fixed = stream.protected | _attribute_spellings(tokens) | NEVER_RENAME | KEYWORDS
    unresolved = set()
    user_unresolved = set()
    runtime = set()
    originals = {}
    inconsistent = set()
    for i, (kind, word) in enumerate(tokens):
        if kind != 'ident':
            continue
        symbol = stream.symbols.get(i)
        if symbol is None:
            # Explicit std references cannot refer to a generated binding.
            if i >= 2 and tokens[i - 1][1] == '::' and tokens[i - 2][1] == 'std':
                continue
            unresolved.add(word)
            if i >= stream.generated_start:
                user_unresolved.add(word)
        else:
            if i < stream.generated_start:
                runtime.add(symbol)
            if originals.setdefault(symbol, word) != word:
                inconsistent.add(symbol)

    aliases = {}
    for symbol, word in originals.items():
        if symbol in inconsistent or word in fixed or len(word.encode()) <= 2:
            continue
        if symbol.startswith('rt'):
            # A generated rt:: use is not proof of a runtime declaration.
            if symbol not in runtime or word in unresolved:
                continue
        elif word in user_unresolved:
            # Runtime internals cannot refer to a later user declaration.
            continue
        aliases[symbol] = Alias(symbol, word)
    result: list[Tok | Alias] = list(tokens)
    for i, symbol in stream.symbols.items():
        if symbol in aliases:
            result[i] = aliases[symbol]
    return result


def _materialize(tokens: list[Tok | Alias], pool: _Pool) -> list[Tok]:
    """Bridge to the spelling-based macro miner, which needs concrete names."""
    counts = Counter(t for t in tokens if isinstance(t, Alias))
    names = {}
    for alias, _ in counts.most_common():
        names[alias] = pool.fresh() if pool.peek_len() < len(alias.original.encode()) else alias.original
    return [('ident', names[t]) if isinstance(t, Alias) else t for t in tokens]


def _plan(stream: Stream) -> tuple[list[str], list[Tok]]:
    spellings = {word for kind, word in stream.tokens if kind == 'ident'}
    excluded = NEVER_RENAME | STD_MEMBERS | POSIX_NAMES | set(MACRO_TYPES) | stream.protected
    pool = _Pool(spellings, excluded)
    toks = _int64c(_materialize(direct_rename(stream), pool))
    # Unresolved names can be compressed only by restoring their spelling
    # through expansion, never by changing their declaration or use.
    prefix = _mine_macros(toks, pool, (spellings | {'int64_t'}) - stream.protected)
    return prefix, toks


def _mine_macros(toks: list[Tok], pool: _Pool, one_words: set[str]) -> list[str]:
    """Greedily macroize by byte saving: single tokens from one_words and
    repeated adjacent pairs (byte-weighted Re-Pair) compete in one heap.
    Each pick is validated by its exact delta (boundary spacing included)
    before committing. Pair bodies may reference earlier aliases, so patterns
    grow hierarchically without a length cap. `toks` is rewritten in place."""
    import heapq
    from itertools import count

    n = len(toks)
    if n < 2:
        return []
    kind = [k for k, _ in toks]
    text = [t for _, t in toks]
    widths = [len(t.encode('utf-8')) for t in text]
    prv = [i - 1 for i in range(n)]
    nxt = [i + 1 if i + 1 < n else -1 for i in range(n)]
    alive = bytearray(b"\x01" * n)
    occ: dict[tuple[Tok, Tok], set[int]] = {}
    occ_freq: dict[tuple[Tok, Tok], int] = {}
    occ1: dict[str, set[int]] = {}

    def pattern_of(l: int, r: int) -> tuple[Tok, Tok]:
        return ((kind[l], text[l]), (kind[r], text[r]))

    def add_occ(left: int, right: int) -> None:
        if kind[left] != "preproc" and kind[right] != "preproc":
            pat = pattern_of(left, right)
            positions = occ.setdefault(pat, set())
            if left not in positions:
                positions.add(left)
                occ_freq[pat] = occ_freq.get(pat, 0) + 1

    def drop_occ(pat: tuple[Tok, Tok], left: int) -> None:
        positions = occ.get(pat)
        if positions and left in positions:
            positions.discard(left)
            occ_freq[pat] -= 1

    for i in range(n - 1):
        add_occ(i, i + 1)
    for i in range(n):
        if kind[i] == "ident" and text[i] in one_words:
            occ1.setdefault(text[i], set()).add(i)

    def spacing(l: int, r: int) -> int:
        return 1 if _needs_space((kind[l], text[l]), (kind[r], text[r])) else 0

    def sample_live(pattern: tuple[Tok, Tok]) -> int:
        """Return a live occurrence of the pattern, discarding dead ones."""
        positions = occ.get(pattern)
        if not positions:
            return -1
        while positions:
            left = next(iter(positions))
            r = nxt[left] if alive[left] else -1
            if r >= 0 and alive[r] and (kind[left], text[left]) == pattern[0] and (kind[r], text[r]) == pattern[1]:
                return left
            drop_occ(pattern, left)
        return -1

    def prune1(word: str) -> int:
        positions = occ1.get(word)
        if not positions:
            return -1
        found = -1
        for node in list(positions):
            if alive[node] and text[node] == word:
                found = node
            else:
                positions.discard(node)
        return found

    def estimate_pair(pattern: tuple[Tok, Tok], left: int) -> int:
        r = nxt[left]
        alias_len = pool.peek_len()
        body_len = widths[left] + widths[r] + spacing(left, r)
        per = body_len - alias_len
        return occ_freq.get(pattern, 0) * per - (alias_len + body_len + 10)

    def estimate_one(word: str) -> int:
        alias_len = pool.peek_len()
        width = len(word.encode())
        return len(occ1[word]) * (width - alias_len) - (alias_len + width + 10)

    def exact_saving(pattern: tuple[Tok, Tok], alias_len: int) -> int:
        """Byte delta of replacing every live occurrence, including boundary
        spacing; dead positions are dropped from the index along the way."""
        total = -(alias_len + sum(len(t.encode()) for _, t in pattern) + int(_needs_space(*pattern)) + 10)
        alias_tok: Tok = ("ident", "x" * alias_len)
        for left in list(occ[pattern]):
            r = nxt[left] if alive[left] else -1
            if r < 0 or not alive[r] or (kind[left], text[left]) != pattern[0] or (kind[r], text[r]) != pattern[1]:
                drop_occ(pattern, left)
                continue
            p, q = prv[left], nxt[r]
            before = widths[left] + spacing(left, r) + widths[r]
            if p >= 0 and kind[p] != "preproc":
                before += spacing(p, left)
            if q >= 0 and kind[q] != "preproc":
                before += spacing(r, q)
            after = alias_len
            if p >= 0 and kind[p] != "preproc" and _needs_space((kind[p], text[p]), alias_tok):
                after += 1
            if q >= 0 and kind[q] != "preproc" and _needs_space(alias_tok, (kind[q], text[q])):
                after += 1
            total += before - after
        return total

    heap: list[tuple[int, int, int, object]] = []
    seq_counter = count()

    def push_pair(pattern: tuple[Tok, Tok]) -> None:
        left = sample_live(pattern)
        if left < 0:
            return
        s = estimate_pair(pattern, left)
        if s > 0:
            heapq.heappush(heap, (-s, next(seq_counter), 1, pattern))

    def push_one(word: str) -> None:
        if prune1(word) < 0:
            return
        s = estimate_one(word)
        if s > 0:
            heapq.heappush(heap, (-s, next(seq_counter), 0, word))

    for pattern in list(occ):
        push_pair(pattern)
    for word in list(occ1):
        push_one(word)
    prefix: list[str] = []
    merges = 0
    while heap and merges < 3000:
        _, _, tag, key = heapq.heappop(heap)
        if tag == 0:
            word = key  # type: ignore[assignment]
            if prune1(word) < 0 or estimate_one(word) <= 0:
                continue
            alias = pool.fresh()
            prefix.append(f"#define {alias} {word}")
            for node in sorted(list(occ1[word])):
                if not alive[node] or text[node] != word:
                    continue
                p, q = prv[node], nxt[node]
                if p >= 0 and kind[p] != "preproc":
                    drop_occ(pattern_of(p, node), p)
                if q >= 0 and kind[q] != "preproc":
                    drop_occ(pattern_of(node, q), node)
                text[node] = alias
                widths[node] = len(alias)
                if p >= 0 and kind[p] != "preproc":
                    add_occ(p, node)
                    push_pair(pattern_of(p, node))
                if q >= 0 and kind[q] != "preproc":
                    add_occ(node, q)
                    push_pair(pattern_of(node, q))
            occ1[word] = set()
            merges += 1
            continue
        pattern = key  # type: ignore[assignment]
        if sample_live(pattern) < 0:
            continue
        if exact_saving(pattern, pool.peek_len()) <= 0:
            continue  # boundary spacing eats the gain; discard this pattern
        left = sample_live(pattern)
        right = nxt[left]
        alias = pool.fresh()
        body = text[left] + (" " if spacing(left, right) else "") + text[right]
        prefix.append(f"#define {alias} {body}")
        for l in sorted(list(occ[pattern])):
            if not alive[l]:
                continue
            r = nxt[l]
            if r < 0 or not alive[r] or (kind[l], text[l]) != pattern[0] or (kind[r], text[r]) != pattern[1]:
                continue
            if text[l] in occ1 and l in occ1[text[l]]:
                occ1[text[l]].discard(l)
            if text[r] in occ1 and r in occ1[text[r]]:
                occ1[text[r]].discard(r)
            sp = spacing(l, r)
            m = len(kind)
            kind.append("ident")
            text.append(alias)
            widths.append(len(alias))
            prv.append(prv[l])
            nxt.append(nxt[r])
            alive.append(1)
            p, q = prv[l], nxt[r]
            if p >= 0:
                nxt[p] = m
            if q >= 0:
                prv[q] = m
            alive[l] = alive[r] = 0
            if p >= 0:
                drop_occ(pattern_of(p, l), p)
                add_occ(p, m)
                push_pair(pattern_of(p, m))
            if q >= 0:
                drop_occ(pattern_of(r, q), r)
                add_occ(m, q)
                push_pair(pattern_of(m, q))
        occ.pop(pattern, None)
        occ_freq.pop(pattern, None)
        merges += 1
    head = next(i for i in range(len(kind)) if alive[i] and prv[i] == -1)
    out: list[Tok] = []
    cur = head
    while cur >= 0:
        out.append((kind[cur], text[cur]))
        cur = nxt[cur]
    toks[:] = out
    return prefix


def _emit(prefix: list[str], toks: list[Tok]) -> str:
    out: list[str] = []
    prev: Tok | None = None
    prefix_done = not prefix
    for tok in toks:
        if tok[0] == "preproc":
            if out and not out[-1].endswith("\n"):
                out.append("\n")
            out.append(tok[1] + "\n")
            prev = tok
            continue
        if not prefix_done:
            # Defines and the std alias must come after the leading #include
            # directives, so system headers are parsed before they take effect.
            out.extend(line + "\n" for line in prefix)
            prefix_done = True
            prev = None
        if prev is not None and prev[0] != "preproc" and _needs_space(prev, tok):
            out.append(" ")
        out.append(tok[1])
        prev = tok
    if not prefix_done:
        out.extend(line + "\n" for line in prefix)
    text = "".join(out)
    return text if text.endswith("\n") else text + "\n"


def golf_text(code: str) -> str:
    """Minify generated C++ text for size (see the module docstring)."""
    return golf_stream(scan(code))


def golf_stream(stream: Stream) -> str:
    # Stringification and token pasting can observe even whitespace in an
    # argument. Preserve the complete unit if such macros are present.
    if any(kind == 'preproc' and re.match(r'\s*(?:#|%:)\s*define\b.*(?:#|%:)', text, re.S)
           for kind, text in stream.tokens):
        return stream.source
    prefix, toks = _plan(stream)
    return _emit(prefix, toks)
