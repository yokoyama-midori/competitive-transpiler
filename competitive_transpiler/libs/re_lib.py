"""re: regular expressions (same syntax and behavior as Python re; strings are assumed ASCII). C++ implementation: runtime/43_re.h (backtracking).

For functions whose result type depends on the pattern group count (findall, split), the pattern must be a string literal (or a variable assigned once
from a string literal) or the result of `re.compile(literal)`. Compiled pattern types differ by group count."""

from __future__ import annotations

import ast

from ..errors import CompileError
from ..types import BOOL, BOTTOM, INT, STR, TDict, TList, TTuple, TVTuple, Type, opt_of
from .registry import INT_KIND, LIBS, Kind, P, STR_KIND, _plain

LIBS.module("re", runtime=("43_re",))

MATCH = LIBS.opaque_type("re.Match", "rt::ReMatch")
PATTERN_0 = LIBS.opaque_type("re.Pattern (groups=0)", "rt::RePattern")
PATTERN_1 = LIBS.opaque_type("re.Pattern (groups=1)", "rt::RePattern")
PATTERN_N = LIBS.opaque_type("re.Pattern (groups>=2)", "rt::RePattern")
PATTERN_ANY = LIBS.opaque_type("re.Pattern", "rt::RePattern")  # group count unknown (pattern is not a string literal)
PATTERNS = (PATTERN_0, PATTERN_1, PATTERN_N, PATTERN_ANY)
OPT_STR = opt_of(STR)

FLAGS = {"re.I": 2, "re.IGNORECASE": 2, "re.L": 4, "re.LOCALE": 4, "re.M": 8, "re.MULTILINE": 8, "re.S": 16, "re.DOTALL": 16,
         "re.U": 32, "re.UNICODE": 32, "re.X": 64, "re.VERBOSE": 64, "re.A": 256, "re.ASCII": 256, "re.NOFLAG": 0}
for _name, _value in FLAGS.items():
    LIBS.const(_name, INT, f"INT64_C({_value})")

# ---- argument kinds
PATTERN_KIND = Kind("str or a compiled pattern", lambda t: t == STR or t in PATTERNS, _plain)
GROUP_KIND = Kind("int or str (group number or name)", lambda t: t == STR or t == INT or t == BOOL,
                  lambda gen, e, code, t: code if t == STR else gen.as_int(code, t))
OPT_STR_KIND = Kind("str or None", lambda t: t == STR or t == OPT_STR or str(t) == "None", lambda gen, e, code, t: code)


# ---- determine the group count from the pattern string (at transpile time)
def single_literal(infer, expr: ast.expr) -> str | None:
    """The value of a string literal, or of a variable assigned a string literal once at module level."""
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value
    if not isinstance(expr, ast.Name):
        return None
    name = expr.id
    binds = 0
    literal: str | None = None
    for node in ast.walk(infer.tree):
        if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, (ast.Store, ast.Del)):
            binds += 1
        elif isinstance(node, ast.arg) and node.arg == name:
            binds += 1
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and node.name == name:
            binds += 1
        elif isinstance(node, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name.split(".")[0]) == name for a in node.names):
            binds += 1
    for s in infer.tree.body:
        if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name) and s.targets[0].id == name
                and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str)):
            literal = s.value.value
    return literal if binds == 1 else None


def const_flags(expr: ast.expr | None) -> int | None:
    """The value of a flags expression (e.g. re.I | re.M), or None if undecidable."""
    if expr is None:
        return 0
    if isinstance(expr, ast.Constant) and isinstance(expr.value, int):
        return expr.value
    if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name) and f"{expr.value.id}.{expr.attr}" in FLAGS:
        return FLAGS[f"{expr.value.id}.{expr.attr}"]
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.BitOr, ast.Add)):
        a, b = const_flags(expr.left), const_flags(expr.right)
        return None if a is None or b is None else a | b
    return None


def count_groups(pattern: str, verbose: bool, line: int | None) -> int:
    """The number of capturing groups in the pattern (`(...)` and `(?P<name>...)`)."""
    if verbose and "#" in pattern:
        raise CompileError("cannot count groups when a re.X (verbose) pattern contains #", line)
    n, i = 0, 0
    while i < len(pattern):
        c = pattern[i]
        if c == "\\":
            i += 2
            continue
        if c == "[":
            i += 1
            if i < len(pattern) and pattern[i] == "^":
                i += 1
            if i < len(pattern) and pattern[i] == "]":
                i += 1
            while i < len(pattern) and pattern[i] != "]":
                i += 2 if pattern[i] == "\\" else 1
            i += 1
            continue
        if c == "(":
            if pattern.startswith("(?#", i):
                j = pattern.find(")", i)
                i = len(pattern) if j < 0 else j + 1
                continue
            if i + 1 < len(pattern) and pattern[i + 1] == "?":
                if pattern.startswith("(?P<", i):
                    n += 1
            else:
                n += 1
        i += 1
    return n


def groups_of(infer, args: dict[str, ast.expr], types: dict[str, Type], e: ast.Call, name: str) -> int:
    """The group count of the pattern argument; a compile error if unknown."""
    t = types.get(name, BOTTOM)
    if t == PATTERN_0:
        return 0
    if t == PATTERN_1:
        return 1
    if t == PATTERN_N:
        return 2
    lit = single_literal(infer, args[name]) if name in args else None
    if lit is None:
        raise CompileError("the result type depends on the pattern group count, so the pattern must be a string literal, "
                           "a variable assigned once, or the result of re.compile(literal)", e.lineno)
    flags = const_flags(args.get("flags"))
    verbose = flags is None or bool(flags & 64) or lit.startswith("(?") and "x" in lit.split(")")[0]
    return count_groups(lit, verbose, e.lineno)


def pattern_type(groups: int) -> Type:
    return PATTERN_0 if groups == 0 else PATTERN_1 if groups == 1 else PATTERN_N


def findall_check(name: str):
    def check(infer, args, types, e, scope):
        n = groups_of(infer, args, types, e, name)
        return TList(STR) if n <= 1 else TList(TVTuple(STR))
    return check


def split_check(name: str):
    def check(infer, args, types, e, scope):
        n = groups_of(infer, args, types, e, name)
        return TList(STR) if n == 0 else TList(OPT_STR)
    return check


def compile_check(infer, args, types, e, scope):
    lit = single_literal(infer, args["pattern"])
    if lit is None:
        return PATTERN_ANY
    flags = const_flags(args.get("flags"))
    verbose = flags is None or bool(flags & 64) or lit.startswith("(?") and "x" in lit.split(")")[0]
    return pattern_type(count_groups(lit, verbose, e.lineno))


# ---- module functions
STRING = P("string", STR_KIND)
FLAGS_P = P("flags", INT_KIND, "INT64_C(0)")
for fname, fn in (("match", "ReMatchFn"), ("search", "ReSearchFn"), ("fullmatch", "ReFullMatchFn")):
    LIBS.func(f"re.{fname}", [P("pattern", PATTERN_KIND), STRING, FLAGS_P], opt_of(MATCH), f"rt::{fn}({{pattern}}, {{string}}, {{flags}})")
LIBS.func("re.compile", [P("pattern", STR_KIND), FLAGS_P], PATTERN_ANY, "rt::ReCompile({pattern}, {flags})", compile_check)
LIBS.func("re.findall", [P("pattern", PATTERN_KIND), STRING, FLAGS_P], TList(STR),
          "rt::ReFindAll<{result_ctype}>(rt::ReGet({pattern}, {flags}), {string}, INT64_C(0), INT64_MAX)", findall_check("pattern"))
LIBS.func("re.finditer", [P("pattern", PATTERN_KIND), STRING, FLAGS_P], TList(MATCH),
          "rt::ReFindIter(rt::ReGet({pattern}, {flags}), {string}, INT64_C(0), INT64_MAX)")
LIBS.func("re.sub", [P("pattern", PATTERN_KIND), P("repl", STR_KIND), STRING, P("count", INT_KIND, "INT64_C(0)"), FLAGS_P], STR,
          "std::get<0>(rt::ReSubn(rt::ReGet({pattern}, {flags}), {repl}, {string}, {count}))")
LIBS.func("re.subn", [P("pattern", PATTERN_KIND), P("repl", STR_KIND), STRING, P("count", INT_KIND, "INT64_C(0)"), FLAGS_P],
          TTuple((STR, INT)), "rt::ReSubn(rt::ReGet({pattern}, {flags}), {repl}, {string}, {count})")
LIBS.func("re.split", [P("pattern", PATTERN_KIND), STRING, P("maxsplit", INT_KIND, "INT64_C(0)"), FLAGS_P], TList(STR),
          "rt::ReSplit<{result_ctype}>(rt::ReGet({pattern}, {flags}), {string}, {maxsplit})", split_check("pattern"))
LIBS.func("re.escape", [P("pattern", STR_KIND)], STR, "rt::ReEscape({pattern})")

# ---- compiled pattern methods
POS = P("pos", INT_KIND, "INT64_C(0)")
ENDPOS = P("endpos", INT_KIND, "INT64_MAX")
for typ in PATTERNS:
    for mname, mode in (("match", "ReRun"), ("search", "ReRun"), ("fullmatch", "ReRun")):
        flag = {"match": 1, "search": 0, "fullmatch": 2}[mname]
        LIBS.method(typ, mname, [STRING, POS, ENDPOS], opt_of(MATCH), f"rt::ReRun({{self}}, {{string}}, {{pos}}, {{endpos}}, {flag})")
    LIBS.method(typ, "finditer", [STRING, POS, ENDPOS], TList(MATCH), "rt::ReFindIter({self}, {string}, {pos}, {endpos})")
    LIBS.method(typ, "sub", [P("repl", STR_KIND), STRING, P("count", INT_KIND, "INT64_C(0)")], STR,
                "std::get<0>(rt::ReSubn({self}, {repl}, {string}, {count}))")
    LIBS.method(typ, "subn", [P("repl", STR_KIND), STRING, P("count", INT_KIND, "INT64_C(0)")], TTuple((STR, INT)),
                "rt::ReSubn({self}, {repl}, {string}, {count})")
    LIBS.attr(typ, "pattern", STR, "({self}).c->pattern")
    LIBS.attr(typ, "flags", INT, "(({self}).c->flags | ((({self}).c->flags & 256) ? 0 : 32))")
    LIBS.attr(typ, "groups", INT, "static_cast<int64_t>(({self}).c->ngroups)")

for typ, n in ((PATTERN_0, 0), (PATTERN_1, 1), (PATTERN_N, 2)):
    LIBS.method(typ, "findall", [STRING, POS, ENDPOS], TList(STR) if n <= 1 else TList(TVTuple(STR)),
                "rt::ReFindAll<{result_ctype}>({self}, {string}, {pos}, {endpos})")
    LIBS.method(typ, "split", [STRING, P("maxsplit", INT_KIND, "INT64_C(0)")], TList(STR) if n == 0 else TList(OPT_STR),
                "rt::ReSplit<{result_ctype}>({self}, {string}, {maxsplit})")


# ---- Match methods and attributes
def group_check(infer, args, types, e, scope):
    n = len(e.args)
    if e.keywords:
        raise CompileError("Match.group does not support keyword arguments", e.lineno)
    if n == 0 or (n == 1 and isinstance(e.args[0], ast.Constant) and e.args[0].value == 0):
        return STR
    return OPT_STR if n == 1 else TVTuple(OPT_STR)


def group_build(v: dict[str, str]) -> str:
    return f"{v['self']}.Group0()" if v["*"] in ("", "INT64_C(0)") else f"{v['self']}.Group({v['*']})"


LIBS.method(MATCH, "group", [], STR, "", group_check, group_build, rest=P("groups", GROUP_KIND))
LIBS.method(MATCH, "__getitem__", [P("group", GROUP_KIND)], OPT_STR, "{self}.Group({group})")
LIBS.method(MATCH, "groups", [P("default", OPT_STR_KIND, "std::optional<rt::Str>()")], TVTuple(OPT_STR), "{self}.Groups({default})")
LIBS.method(MATCH, "groupdict", [P("default", OPT_STR_KIND, "std::optional<rt::Str>()")], TDict(STR, OPT_STR), "{self}.GroupDict({default})")
LIBS.method(MATCH, "start", [P("group", GROUP_KIND, "")], INT, "{self}.Start({group})")
LIBS.method(MATCH, "end", [P("group", GROUP_KIND, "")], INT, "{self}.End({group})")
LIBS.method(MATCH, "span", [P("group", GROUP_KIND, "")], TTuple((INT, INT)), "{self}.Span({group})")
LIBS.attr(MATCH, "string", STR, "({self}).String()")
LIBS.attr(MATCH, "pos", INT, "({self}).pos")
LIBS.attr(MATCH, "endpos", INT, "({self}).endpos")
LIBS.attr(MATCH, "lastindex", opt_of(INT), "({self}).LastIndex()")
LIBS.attr(MATCH, "lastgroup", OPT_STR, "({self}).LastGroup()")
