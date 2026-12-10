"""Minify generated C++ (--compact): strip comments and whitespace, shorten
keywords with macros, and rename identifiers.

The input is code produced by this transpiler (bundled runtime included), a
restricted subset of C++: string literals never span lines, there are no raw
strings or digraphs, and identifiers are ASCII. A small scanner is therefore
enough. Renaming replaces whole identifier tokens by spelling using an
injective map, so every declaration and use stays consistent without scope
analysis; names owned by the standard library or system macros are left alone.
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

# Identifier spellings that must never be renamed by the spelling map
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
j0 j1 y0 y1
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

_PUNCTS = ("<<=", ">>=", "<=>", "->*", "...", "::", "->", "++", "--", "<<", ">>", "<=", ">=", "==", "!=",
           "&&", "||", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", ".*")
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NUMBER_RE = re.compile(r"(?:0[xX][0-9a-fA-F']+|0[bB][01']+|0[oO][0-7']+"
                        r"|\.[0-9][0-9']*(?:[eEpP][+-]?[0-9']*)?"
                        r"|[0-9][0-9']*(?:\.[0-9']*)?(?:[eEpP][+-]?[0-9']*)?)[A-Za-z_]*")
Tok = tuple[str, str]  # (kind, text); kinds: ident, number, string, punct, preproc


def _splice(code: str) -> str:
    """Translation phase 2: remove backslash-newline pairs everywhere."""
    return code.replace("\\\r\n", "").replace("\\\n", "")


def _tokenize(code: str) -> list[Tok]:
    code = _splice(code)
    toks: list[Tok] = []
    i, n = 0, len(code)
    line_start = True  # only whitespace seen since the last newline
    while i < n:
        c = code[i]
        if c in " \t\r":
            i += 1
            continue
        if c == "\n":
            i += 1
            line_start = True
            continue
        if line_start and c == "#":
            j = code.find("\n", i)
            if j < 0:
                j = n
            toks.append(("preproc", code[i:j].rstrip()))
            i = j
            continue
        line_start = False
        if code.startswith("//", i):
            j = code.find("\n", i)
            i = n if j < 0 else j
            continue
        if code.startswith("/*", i):
            j = code.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == '"' or c == "'":
            j = i + 1
            while j < n:
                if code[j] == "\\":
                    j += 2
                    continue
                if code[j] == c:
                    j += 1
                    break
                j += 1
            toks.append(("string", code[i:j]))
            i = j
            continue
        m = _IDENT_RE.match(code, i)
        if m:
            toks.append(("ident", m.group()))
            i = m.end()
            continue
        if c.isdigit() or (c == "." and i + 1 < n and code[i + 1].isdigit()):
            m = _NUMBER_RE.match(code, i)
            toks.append(("number", m.group()))
            i = m.end()
            continue
        for p in _PUNCTS:
            if code.startswith(p, i):
                toks.append(("punct", p))
                i += len(p)
                break
        else:
            toks.append(("punct", c))
            i += 1
    return toks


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


def _std_members(toks: list[Tok]) -> set[str]:
    """Spellings used as members of std:: (never renamed)."""
    return {toks[k][1] for k in range(1, len(toks))
            if toks[k][0] == "ident" and toks[k - 1] == ("punct", "::") and _qualifier_root(toks, k - 1) == "std"}


def _qualifier_root(toks: list[Tok], colons: int) -> str | None:
    """The root spelling of a qualified name whose `::` is at index `colons`:
    walk back over template arguments and earlier qualifiers (a::b<T>::c -> a)."""
    pos = colons - 1
    while pos >= 0:
        kind, text = toks[pos]
        if text in (">", ">>", ">>="):
            depth = 2 if text.startswith(">>") else 1
            pos -= 1
            while pos >= 0 and depth:
                t = toks[pos][1]
                if t in (">", ">>", ">>="):
                    depth += 2 if t.startswith(">>") else 1
                elif t == "<":
                    depth -= 1
                pos -= 1
            if pos < 0:
                return None
            continue
        if kind == "ident":
            if pos >= 2 and toks[pos - 1] == ("punct", "::"):
                pos -= 2
                continue
            return text
        return None
    return None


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

    def _ensure(self, index: int) -> None:
        while len(self._buffer) <= index:
            self._buffer.append(next(self._gen))

    def fresh(self) -> str:
        self._ensure(self._index)
        name = self._buffer[self._index]
        self._index += 1
        return name

    def peek_len(self) -> int:
        self._ensure(self._index)
        return len(self._buffer[self._index])


def _plan(toks: list[Tok]) -> tuple[list[str], list[Tok]]:
    """Stage 1 renames declared/qualified identifiers. Stage 2 macroizes
    single tokens (keywords, std, standard-library names) and then repeated
    token patterns (see _mine_macros), each chosen by estimated byte saving.
    Returns the prefix lines and the transformed token stream."""
    freq = Counter(text for kind, text in toks if kind == "ident")
    spellings = set(freq)
    # Identifiers inside preprocessor lines are not renamed, but fresh short
    # names must not collide with them either (macro expansion would hit them).
    for kind, text in toks:
        if kind == "preproc":
            spellings.update(_IDENT_RE.findall(text))
    std_members = _std_members(toks)
    excluded = std_members | NEVER_RENAME | STD_MEMBERS | POSIX_NAMES | set(MACRO_TYPES) | _attribute_spellings(toks)
    declared = _declared(toks)
    # Spellings qualified by anything other than our own namespaces or a type
    # declared in this TU (global ::close, std::char_traits<...>::eof, ...)
    # belong to external declarations and are never renamed.
    for k in range(1, len(toks)):
        if toks[k][0] == "ident" and toks[k - 1] == ("punct", "::"):
            qual = _qualifier_root(toks, k - 1)
            if qual not in ("rt", "pyrt", "user", "std") and qual not in declared:
                excluded.add(toks[k][1])
    pool = _Pool(spellings, excluded)
    rename: dict[str, str] = {}
    # Stage 1: identifier renames. Undeclared spellings are system names
    # (getcontext, ucontext_t, ...) and stay untouched.
    qualified: set[str] = set()
    for k in range(2, len(toks)):
        if toks[k][0] == "ident" and toks[k - 1] == ("punct", "::") and toks[k - 2][1] in ("rt", "pyrt", "user"):
            qualified.add(toks[k][1])
            qualified.add(toks[k - 2][1])
    candidates = [w for w in spellings
                  if w not in KEYWORDS and w not in excluded and w not in rename and len(w) >= 2
                  and (w in qualified or w in declared or re.fullmatch(r"_py_[A-Za-z]+[0-9]+", w))
                  and not w.startswith("__")  # reserved names: __attribute__, __builtin_*, ...
                  and not re.fullmatch(r"st_[a-z]+", w)  # struct stat field names (st_size, ...)
                  and not re.fullmatch(r"[A-Z][A-Z0-9_]*", w)]  # screaming-snake names are macros
    candidates.sort(key=lambda w: (-freq[w] * len(w), w))
    for word in candidates:
        short = pool.fresh()
        if freq[word] * (len(word) - len(short)) > 0:
            rename[word] = short
    toks = [(kind, rename.get(text, text) if kind == "ident" else text) for kind, text in toks]
    # Stage 2: unified greedy macro selection. One-token candidates
    # (keywords, std, standard-library names) and repeated token pairs
    # compete by estimated byte saving in _mine_macros.
    macro_words = KEYWORDS | set(MACRO_TYPES) | std_members | STD_MEMBERS | {"std"}
    prefix = _mine_macros(toks, pool, macro_words)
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
    prv = [i - 1 for i in range(n)]
    nxt = [i + 1 if i + 1 < n else -1 for i in range(n)]
    alive = bytearray(b"\x01" * n)
    occ: dict[tuple[Tok, Tok], set[int]] = {}
    occ1: dict[str, set[int]] = {}

    def pattern_of(l: int, r: int) -> tuple[Tok, Tok]:
        return ((kind[l], text[l]), (kind[r], text[r]))

    def add_occ(left: int, right: int) -> None:
        if kind[left] != "preproc" and kind[right] != "preproc":
            occ.setdefault(pattern_of(left, right), set()).add(left)

    for i in range(n - 1):
        add_occ(i, i + 1)
    for i in range(n):
        if kind[i] == "ident" and text[i] in one_words:
            occ1.setdefault(text[i], set()).add(i)

    def spacing(l: int, r: int) -> int:
        return 1 if _needs_space((kind[l], text[l]), (kind[r], text[r])) else 0

    def prune(pattern: tuple[Tok, Tok]) -> int:
        """Drop dead positions from a pattern; return a live left node or -1."""
        positions = occ.get(pattern)
        if not positions:
            return -1
        found = -1
        for left in list(positions):
            r = nxt[left] if alive[left] else -1
            if r >= 0 and alive[r] and (kind[left], text[left]) == pattern[0] and (kind[r], text[r]) == pattern[1]:
                found = left
            else:
                positions.discard(left)
        return found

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
        body_len = len(text[left]) + len(text[r]) + spacing(left, r)
        per = len(text[left]) + len(text[r]) + spacing(left, r) - alias_len
        return len(occ[pattern]) * per - (alias_len + body_len + 10)

    def estimate_one(word: str) -> int:
        alias_len = pool.peek_len()
        return len(occ1[word]) * (len(word) - alias_len) - (alias_len + len(word) + 10)

    def exact_saving(pattern: tuple[Tok, Tok], alias_len: int) -> int:
        """Byte delta of replacing every occurrence, including boundary spacing."""
        total = -(alias_len + len(pattern[0][1]) + len(pattern[1][1]) + 10)
        for left in occ[pattern]:
            r = nxt[left]
            p, q = prv[left], nxt[r]
            before = len(text[left]) + spacing(left, r) + len(text[r])
            if p >= 0 and kind[p] != "preproc":
                before += spacing(p, left)
            if q >= 0 and kind[q] != "preproc":
                before += spacing(r, q)
            after = alias_len
            alias_tok: Tok = ("ident", "x" * alias_len)
            if p >= 0 and kind[p] != "preproc" and _needs_space((kind[p], text[p]), alias_tok):
                after += 1
            if q >= 0 and kind[q] != "preproc" and _needs_space(alias_tok, (kind[q], text[q])):
                after += 1
            total += before - after
        return total

    heap: list[tuple[int, int, int, object]] = []
    seq_counter = count()

    def push_pair(pattern: tuple[Tok, Tok]) -> None:
        left = prune(pattern)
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
                    occ.get(pattern_of(p, node), set()).discard(p)
                if q >= 0 and kind[q] != "preproc":
                    occ.get(pattern_of(node, q), set()).discard(node)
                text[node] = alias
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
        left = prune(pattern)
        if left < 0:
            continue
        if exact_saving(pattern, pool.peek_len()) <= 0:
            continue  # boundary spacing eats the gain; discard this pattern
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
            if text[l] in occ1:
                occ1[text[l]].discard(l)
            if text[r] in occ1:
                occ1[text[r]].discard(r)
            sp = spacing(l, r)
            m = len(kind)
            kind.append("ident")
            text.append(alias)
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
                occ.get(pattern_of(p, l), set()).discard(p)
                add_occ(p, m)
                push_pair(pattern_of(p, m))
            if q >= 0:
                occ.get(pattern_of(r, q), set()).discard(r)
                add_occ(m, q)
                push_pair(pattern_of(m, q))
        occ.pop(pattern, None)
        merges += 1
    head = next(i for i in range(len(kind)) if alive[i] and prv[i] == -1)
    out: list[Tok] = []
    cur = head
    while cur >= 0:
        out.append((kind[cur], text[cur]))
        cur = nxt[cur]
    toks[:] = out
    return prefix


_STMT_STARTERS = {"return", "if", "else", "while", "for", "switch", "catch", "sizeof", "new", "delete",
                  "throw", "case", "goto", "do", "co_return", "co_yield"}


def _declared(toks: list[Tok]) -> set[str]:
    """Identifier spellings declared somewhere in the TU, spotted textually:
    a type-ish token (a type name, a type keyword, `>`, `*`, `&`) followed by
    the name and then `(`, `;`, `=`, `[` or `:` (range-for)."""
    declared: set[str] = set()
    for i, (kind, text) in enumerate(toks):
        if kind != "ident" or not i:
            continue
        pkind, ptext = toks[i - 1]
        ntext = toks[i + 1][1] if i + 1 < len(toks) else ""
        prev_is_type = (ptext in ("class", "struct", "union", "enum", "namespace", "typedef", ">", "*", "&", "&&")
                        or (pkind == "ident" and ptext not in _STMT_STARTERS))
        # `extern` declarations name symbols owned by other translation units
        # (e.g. extern "C" char** environ) and must keep their spelling.
        is_extern = any(prev_text == "extern" for _, prev_text in toks[max(0, i - 4):i])
        if prev_is_type and ntext in ("(", ";", "=", "[", ":", "{", ")", ",", "<") and not is_extern:
            declared.add(text)
    return declared


def _needs_space(a: Tok, b: Tok) -> bool:
    if a[0] in ("ident", "number") and b[0] in ("ident", "number"):
        return True
    if a[0] == "ident" and b[0] == "string" and a[1] in ("L", "u", "U", "R", "u8"):
        return True  # would re-lex as an encoding-prefixed literal (u"...", L'x')
    if a[1][-1] == b[1][0] and a[1][-1] in "+-<>/":
        return True
    if a[1][-1] in "<>" and b[1][0] == "=":  # template brackets must not merge into <= / >=
        return True
    return a[1].endswith("/") and b[1][0] in "/*"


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
    toks = _int64c(_tokenize(code))
    prefix, toks = _plan(toks)
    return _emit(prefix, toks)
