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

import re
from collections import Counter
from itertools import product

KEYWORDS = frozenset("""
alignas alignof and and_eq asm auto bitand bitor bool break case catch char char8_t char16_t char32_t
class compl concept const consteval constexpr constinit const_cast continue co_await co_return co_yield
decltype default delete do double dynamic_cast else enum explicit export extern false float for friend
goto if inline int long mutable namespace new noexcept not not_eq nullptr operator or or_eq private
protected public register reinterpret_cast requires return short signed sizeof static static_assert
static_cast struct switch template this thread_local throw true try typedef typeid typename union
unsigned using virtual void volatile wchar_t while xor xor_eq
""".split())

# Typedef names from system headers; shortened through macros like keywords.
MACRO_TYPES = ("int64_t", "uint64_t", "int32_t", "uint32_t", "size_t", "ssize_t")

# Identifier spellings that must never be renamed by the spelling map
# (INT64_C is rewritten by pattern instead; main is the entry point).
NEVER_RENAME = {"main", "INT64_C", "stdin", "stdout", "stderr"}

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
upper_bound value value_or valueless_by_exception visit eof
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


def _std_members(toks: list[Tok]) -> set[str]:
    """Spellings used as members of std:: (never renamed)."""
    excluded: set[str] = set()
    for k in range(2, len(toks)):
        if toks[k][0] == "ident" and toks[k - 1] == ("punct", "::") and toks[k - 2] == ("ident", "std"):
            excluded.add(toks[k][1])
    # chains: std::a::b keeps b out of the rename map too
    changed = True
    while changed:
        changed = False
        for k in range(2, len(toks)):
            if toks[k][0] == "ident" and toks[k - 1] == ("punct", "::") and toks[k - 2][1] in excluded:
                if toks[k][1] not in excluded:
                    excluded.add(toks[k][1])
                    changed = True
    return excluded


_FIRST = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_"
_REST = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"


def _name_pool():
    length = 1
    while True:
        for picked in product(_FIRST, *([_REST] * (length - 1))):
            yield "".join(picked)
        length += 1


def _plan(toks: list[Tok]) -> tuple[list[str], dict[str, str]]:
    """Compute the prefix lines (#define macros and the std alias) and the
    spelling -> short name map (keyword macros and identifier renames)."""
    freq = Counter(text for kind, text in toks if kind == "ident")
    spellings = set(freq)
    # Identifiers inside preprocessor lines are not renamed, but fresh short
    # names must not collide with them either (macro expansion would hit them).
    for kind, text in toks:
        if kind == "preproc":
            spellings.update(_IDENT_RE.findall(text))
    excluded = _std_members(toks) | NEVER_RENAME | STD_MEMBERS
    # A spelling used as a member anywhere (.x / ->x) is never renamed: the same
    # spelling may name a standard-library member on a different receiver type.
    excluded |= {text for (kind, text), (pkind, ptext) in zip(toks[1:], toks) if kind == "ident" and ptext in (".", "->")}
    # Only spellings that appear qualified by our own namespaces are renamed.
    # Unqualified system names (getcontext, ucontext_t, stdout, ...) are never
    # qualified that way, so they stay untouched without a denylist.
    qualified: set[str] = set()
    for k in range(2, len(toks)):
        if toks[k][0] == "ident" and toks[k - 1] == ("punct", "::") and toks[k - 2][1] in ("rt", "pyrt", "user"):
            qualified.add(toks[k][1])
            qualified.add(toks[k - 2][1])
    pool = _name_pool()

    def fresh() -> str:
        for name in pool:
            if name not in spellings and name not in KEYWORDS and name not in excluded:
                return name
        raise AssertionError("unreachable")

    rename: dict[str, str] = {}
    prefix: list[str] = []
    # Keyword/type macros, most valuable first.
    macro_candidates = [w for w in sorted(KEYWORDS | set(MACRO_TYPES), key=lambda w: (-freq[w] * len(w), w))
                        if freq[w] and len(w) >= 4]
    for word in macro_candidates:
        short = fresh()
        if freq[word] * (len(word) - len(short)) > len(short) + len(word) + 9:  # the #define line itself
            rename[word] = short
            prefix.append(f"#define {short} {word}")
    # Standard library alias: renaming `std` itself (it is the most frequent
    # candidate, so it receives a short name) plus one alias declaration.
    if "std" in spellings:
        rename["std"] = fresh()
        prefix.append(f"namespace {rename['std']} = std;")
    # Identifier renames, largest estimated saving first.
    candidates = [w for w in spellings
                  if w not in KEYWORDS and w not in excluded and w not in rename and len(w) >= 2
                  and w in qualified
                  and not re.fullmatch(r"[A-Z][A-Z0-9_]*", w)]  # screaming-snake names are macros
    candidates.sort(key=lambda w: (-freq[w] * len(w), w))
    for word in candidates:
        short = fresh()
        if freq[word] * (len(word) - len(short)) > 0:
            rename[word] = short
    return prefix, rename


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
    prefix, rename = _plan(toks)
    if rename:
        toks = [(kind, rename.get(text, text) if kind == "ident" else text) for kind, text in toks]
    if "std" in rename:
        pass  # the alias line is already part of the prefix
    return _emit(prefix, toks)
