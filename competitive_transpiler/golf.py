"""Minify generated C++ (--compact): strip comments and whitespace, shorten
keywords with macros, and rename identifiers.

The input is code produced by this transpiler (bundled runtime included).
Direct renaming requires binding information. Macro aliases can still
compress tokens that must retain their original spelling after expansion.
"""

from __future__ import annotations

import heapq
import re
from collections import Counter
from dataclasses import dataclass
from itertools import count, product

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
# allocator_traits also looks up allocator members from outside the runtime.
NEVER_RENAME = {"main", "INT64_C", "stdin", "stdout", "stderr", "value_type", "allocate", "deallocate"}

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


_FIRST = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
_REST = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"


def _name_pool():
    length = 1
    while True:
        for picked in product(_FIRST, *([_REST] * (length - 1))):
            yield "".join(picked)
        length += 1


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


Token = Tok | Alias
Pattern = tuple[Token, ...]
Definitions = dict[Alias, Pattern]
_PLACEHOLDER = ('ident', 'xx')


def _estimate(token: Token) -> Tok:
    return _PLACEHOLDER if isinstance(token, Alias) else token


def _space(a: Tok | None, b: Tok | None) -> int:
    return int(bool(a and b and a[0] != 'preproc' and b[0] != 'preproc' and _needs_space(a, b)))


def _width(tokens: list[Tok]) -> int:
    return sum(len(t[1].encode()) for t in tokens) + sum(_space(a, b) for a, b in zip(tokens, tokens[1:]))


def _eligible(t: Token) -> bool:
    return isinstance(t, Alias) or (t[0] != 'preproc' and '\n' not in t[1] and t[1] not in ('#', '##', '%:', '%:%:'))


def _repeats(body: list[Token]):
    """Yield repeated prefixes and their occurrences, bounded to 48 tokens."""
    # Use one code point per token for compact suffix keys. Barriers cannot
    # participate in a match, even if two directives are identical.
    ids = {}
    keys = [ids.setdefault(t, len(ids) + 1) if _eligible(t) else 0 for t in body]
    if len(ids) > 0x10ffff:
        return
    packed = ''.join(map(chr, keys))
    order = sorted(range(len(keys)), key=lambda i: packed[i:i + 48])
    stack = []
    for j in range(1, len(order) + 1):
        length = 0
        if j < len(order):
            a, b = order[j - 1], order[j]
            limit = min(48, len(keys) - max(a, b))
            while length < limit and keys[a + length] and keys[a + length] == keys[b + length]:
                length += 1
        # An interval ends when the next suffix has a shorter common prefix.
        start = j - 1
        while stack and stack[-1][0] > length:
            width, start = stack.pop()
            yield width, order[start:j]
        if length >= 3 and (not stack or stack[-1][0] < length):
            stack.append((length, start))


def _long_macros(body: list[Token], definitions: Definitions) -> list[Token]:
    """Find profitable repeats even when no individual pair pays for a definition."""
    tokens = [_estimate(t) for t in body]
    # Prefix sums make the cost of scoring a repeat independent of its length.
    widths = [0]
    for i, t in enumerate(tokens):
        widths.append(widths[-1] + len(t[1].encode()) + (_space(tokens[i - 1], t) if i else 0))
    candidates = []
    for length, starts in _repeats(body):
        i = starts[0]
        width = widths[i + length] - widths[i] - (_space(tokens[i - 1], tokens[i]) if i else 0)
        gain = len(starts) * (width - 2) - (12 + width)
        if gain > 0:
            candidates.append((gain, length, width, starts))
    occupied = bytearray(len(body))
    replacements = {}
    for _, length, width, starts in sorted(candidates, key=lambda c: -c[0]):
        if len(definitions) >= 3000:
            break
        selected = []
        gain = -(12 + width)
        end = -1
        for i in sorted(starts):
            if i < end or any(occupied[i:i + length]):
                continue
            left = _PLACEHOLDER if i == end else (tokens[i - 1] if i else None)
            end = i + length
            right = tokens[end] if end < len(tokens) else None
            gain += (width - 2 + _space(left, tokens[i]) + _space(tokens[end - 1], right)
                     - _space(left, _PLACEHOLDER) - _space(_PLACEHOLDER, right))
            selected.append(i)
        if gain <= 0:
            continue
        alias = Alias(f'macro{len(definitions)}', '')
        definitions[alias] = tuple(body[selected[0]:selected[0] + length])
        for i in selected:
            occupied[i:i + length] = b'\1' * length
            tokens[i] = tokens[i + length - 1] = _PLACEHOLDER
            replacements[i] = alias
    return [replacements.get(i, t) for i, t in enumerate(body) if not occupied[i] or i in replacements]


def _mine_macros(tokens: list[Token]) -> tuple[list[Token], Definitions]:
    """Hide possible function-like system macro calls from both mining stages.

    Argument collection happens before expansion: hiding an opening parenthesis,
    comma or closing parenthesis inside another macro can change the invocation.
    Treat each complete invocation as an opaque directive until mining ends.
    """
    calls = []
    masked = []
    start = 0
    for i, t in enumerate(tokens):
        if (i < start or isinstance(t, Alias) or t[0] != 'ident' or not t[1].isupper()
                or i + 1 == len(tokens) or tokens[i + 1] != ('punct', '(')):
            continue
        end = i + 2
        depth = 1
        while depth and end < len(tokens):
            depth += (tokens[end] == ('punct', '(')) - (tokens[end] == ('punct', ')'))
            end += 1
        masked.extend(tokens[start:i])
        masked.append(('preproc', ''))  # An empty directive cannot come from the lexer.
        calls.append(tokens[i:end])
        start = end
    if not calls:
        return _compress(tokens)
    masked.extend(tokens[start:])
    body, definitions = _compress(masked)
    restored = []
    pending = iter(calls)
    for t in body:
        if t == ('preproc', ''):
            restored.extend(next(pending))
        else:
            restored.append(t)
    return restored, definitions


def _compress(tokens: list[Token]) -> tuple[list[Token], Definitions]:
    """Byte-weighted Re-Pair. Stable list indices preserve source order.

    Store only live occurrences. A merge keeps the left slot, so only pairs
    touching a changed slot need to be reindexed. Singles compete with pairs.
    """
    definitions: Definitions = {}
    n = len(tokens)
    prev = list(range(-1, n - 1))
    nxt = list(range(1, n + 1))
    work = tokens.copy()
    positions: dict[Pattern, set[int]] = {}
    dirty: dict[Pattern, None] = {}
    heap = []
    serial = count()
    versions = {}

    def update(i: int, add: bool, *, pair_only: bool = False) -> None:
        if not 0 <= i < n or not _eligible(work[i]):
            return
        t = work[i]
        j = nxt[i]
        if not pair_only and not isinstance(t, Alias) and len(t[1].encode()) > 2:
            change((t,), i, add)
        if j < n and _eligible(work[j]):
            change((t, work[j]), i, add)

    def change(pattern: Pattern, i: int, add: bool) -> None:
        if add:
            positions.setdefault(pattern, set()).add(i)
        else:
            positions[pattern].remove(i)
        dirty[pattern] = None

    def enqueue() -> None:
        for pattern in dirty:
            freq = len(positions[pattern])
            versions.pop(pattern, None)
            if freq < 2:
                continue
            width = _width([_estimate(t) for t in pattern])
            saving = freq * (width - 2) - (12 + width)
            if saving > 0:
                version = versions[pattern] = next(serial)
                heapq.heappush(heap, (-saving, version, pattern, width))
        dirty.clear()

    def neighbor(i: int) -> Tok | None:
        return _estimate(work[i]) if 0 <= i < n else None

    for i in range(n):
        update(i, True)
    enqueue()
    while heap and len(definitions) < 3000:
        _, version, pattern, width = heapq.heappop(heap)
        if versions.get(pattern) != version:
            continue
        pair = len(pattern) == 2
        selected = []
        saving = -(12 + width)  # '#define ' + two letters + space + body + newline
        first, last = _estimate(pattern[0]), _estimate(pattern[-1])
        end = -2
        for i in sorted(positions[pattern]):
            if i == end:
                continue  # overlaps the preceding pair
            left = _PLACEHOLDER if prev[i] == end else neighbor(prev[i])
            end = nxt[i] if pair else i
            right = neighbor(nxt[end])
            # The left neighbor may already have been replaced in this batch.
            saving += (width - 2 + _space(left, first) + _space(last, right)
                       - _space(left, _PLACEHOLDER) - _space(_PLACEHOLDER, right))
            selected.append(i)
        if saving <= 0:
            continue
        alias = Alias(f'macro{len(definitions)}', '')
        definitions[alias] = pattern
        for i in selected:
            update(prev[i], False, pair_only=True)
            update(i, False)
            if pair:
                j = nxt[i]
                update(j, False)
                nxt[i] = nxt[j]
                if nxt[i] < n:
                    prev[nxt[i]] = i
            work[i] = alias
            update(prev[i], True, pair_only=True)
            update(i, True)
        enqueue()
    result = []
    i = 0
    while i < n:
        result.append(work[i])
        i = nxt[i]
    # Rebuild the suffix order once to catch repeats formed by the first batch.
    for _ in range(2):
        before = len(definitions)
        result = _long_macros(result, definitions)
        if len(definitions) == before or len(definitions) >= 3000:
            break
    return result, definitions


# Reserved spellings for both macro names and direct renames in C++17.
_RESERVED = (KEYWORDS | NEVER_RENAME | STD_MEMBERS | POSIX_NAMES | set(MACRO_TYPES)
             | set('alignas alignof asm likely unlikely assume deprecated fallthrough nodiscard noreturn '
                   'maybe_unused carries_dependency no_unique_address EIO EOF M_E NAN errno linux unix'.split()))


def _assign(body: list[Token], definitions: Definitions, blocked: set[str]) -> dict[Alias, Tok]:
    counts = Counter(t for t in body if isinstance(t, Alias))
    for alias, pattern in definitions.items():
        counts[alias] += 1
        counts.update(t for t in pattern if isinstance(t, Alias))
    pool = (w for w in _name_pool() if w not in blocked and w not in _RESERVED and '__' not in w)
    names = {}
    for alias in sorted(counts, key=lambda a: (-counts[a], a.symbol)):
        word = next(pool)
        if alias.original and len(word) >= len(alias.original.encode()):
            word = alias.original
        names[alias] = ('ident', word)
    return names


def _resolve(tokens, names: dict[Alias, Tok]) -> list[Tok]:
    return [names[t] if isinstance(t, Alias) else t for t in tokens]


def _inline_candidates(body: list[Token], definitions: Definitions, names: dict[Alias, Tok],
                       patterns: dict[Alias, list[Tok]]) -> dict[Alias, Pattern]:
    """Measure removal of each definition independently at the current spellings."""
    # Start with the bytes freed by removing each definition line. Charge
    # each use for the change in width and both surrounding token boundaries.
    widths = {a: _width(p) for a, p in patterns.items()}
    saved = {a: 10 + len(names[a][1]) + w for a, w in widths.items()}
    for seq in (body, *definitions.values()):
        for i, a in enumerate(seq):
            if not isinstance(a, Alias) or a not in definitions:
                continue
            left = seq[i - 1] if i else None
            right = seq[i + 1] if i + 1 < len(seq) else None
            # For consecutive references, count their common boundary once
            # in the original state and once in the fully expanded state.
            if left == a:
                left = patterns[a][-1]
            elif isinstance(left, Alias):
                left = names[left]
            if isinstance(right, Alias):
                right = names[right]
            saved[a] += (len(names[a][1]) - widths[a] + _space(left, names[a]) + _space(names[a], right)
                         - _space(left, patterns[a][0]) - _space(patterns[a][-1], right))
    remove = {a: (('ident', a.original),) for a, t in names.items()
              if a.original and len(t[1]) >= len(a.original.encode())}
    for a, pattern in definitions.items():
        if saved[a] > 0:
            remove[a] = tuple(_expand(pattern, remove))
    return remove


def _expand(seq, remove: dict[Alias, Pattern]) -> list[Token]:
    result = []
    for t in seq:
        if isinstance(t, Alias) and t in remove:
            result.extend(remove[t])
        else:
            result.append(t)
    return result


def _finalize(body: list[Token], definitions: Definitions, blocked: set[str]) -> str:
    best = None
    best_size = None
    for _ in range(8):
        names = _assign(body, definitions, blocked)
        patterns = {a: _resolve(p, names) for a, p in definitions.items()}
        prefix = [f'#define {names[a][1]} ' + _emit([], p).removesuffix('\n') for a, p in patterns.items()]
        output = _emit(prefix, _resolve(body, names))
        size = len(output.encode())
        if best_size is not None and size >= best_size:
            break
        best, best_size = output, size
        remove = _inline_candidates(body, definitions, names, patterns)
        if not remove:
            break
        body = _expand(body, remove)
        definitions = {a: tuple(_expand(p, remove)) for a, p in definitions.items() if a not in remove}
    assert best is not None
    return best


def _safe_prefix(tokens: list[Tok]) -> bool:
    """Insert defines only outside conditionals, after system headers."""
    depth = 0
    started = False
    included = set()
    for kind, text in tokens:
        if kind != 'preproc':
            if depth and not started:
                return False
            started = True
            continue
        directive = re.match(r'\s*(?:#|%:)\s*(\w+)\s*(.*)', text)
        if not directive:
            continue
        name, rest = directive.groups()
        if name in ('if', 'ifdef', 'ifndef'):
            depth += 1
        elif name == 'endif':
            depth -= 1
        elif name == 'define' and re.match(r'\w+\(', rest):
            # Argument collection precedes expansion: hiding a comma or a
            # parenthesis in an alias can change a function-like macro call.
            return False
        elif name == 'include':
            header = rest.split()[0] if rest else ''
            if started and header not in included:
                return False
            if not depth and header.startswith('<'):
                included.add(header)
    return depth == 0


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
            # System headers must be parsed before the aliases take effect.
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
    blocked = {word for kind, word in stream.tokens if kind == 'ident'} | stream.protected
    tokens = direct_rename(stream)
    # A functional cast avoids overload ambiguity with long-long literals.
    body = [('ident', 'int64_t') if t == ('ident', 'INT64_C') else t for t in tokens]
    body, definitions = _mine_macros(body) if _safe_prefix(stream.tokens) else (body, {})
    return _finalize(body, definitions, blocked)
