"""Names and special cases for supported standard-library features."""

from __future__ import annotations

from .builtin_ops import UNARY_CONVERSIONS
from .libs import LIBS

SUPPORTED_MODULES = (
    "atexit",
    "sys",
    "math",
    "heapq",
    "bisect",
    "collections",
    "functools",
    "itertools",
    "operator",
    "time",
    "copy",
    "random",
    "fractions",
    "os",
    "string",
    "io",
    "pprint",
) + tuple(LIBS.modules)
# modules whose imports are skipped (used only in annotations)
IGNORED_MODULES = ("typing", "__future__", "abc")

# names treated as modules (e.g. from `from sys import stdin` or intermediate names in `sys.stdin.readline`)
MODULE_PATHS = {
    "atexit",
    "builtins",
    "sys",
    "sys.stdin",
    "sys.stdout",
    "sys.stderr",
    "sys.stdin.buffer",
    "sys.stdout.buffer",
    "math",
    "heapq",
    "bisect",
    "collections",
    "functools",
    "itertools",
    "itertools.chain",
    "operator",
    "time",
    "copy",
    "random",
    "fractions",
    "os",
    "os.path",
    "string",
    "io",
    "pprint",
} | LIBS.module_paths

BUILTINS = {
    "print",
    "input",
    "pow",
    "repr",
    *UNARY_CONVERSIONS,
    "format",
    "filter",
    "tuple",
    "hash",
    "iter",
    "next",
    "divmod",
    "__nn",
    "int",
    "float",
    "complex",
    "str",
    "bool",
    "len",
    "abs",
    "round",
    "min",
    "max",
    "sum",
    "sorted",
    "reversed",
    "list",
    "range",
    "any",
    "all",
    "map",
    "enumerate",
    "zip",
    "set",
    "frozenset",
    "dict",
    "isinstance",
    "bytearray",
    "bytes",
    "memoryview",
    "ascii",
    "slice",
    "callable",
    "type",
    "__type_is",
}


EXPORTED_BUILTINS = {name for name in BUILTINS if not name.startswith("__")} | {
    "open"
}


def qualified_builtin(path: str | None) -> str | None:
    if path is not None and path.startswith("builtins."):
        name = path.removeprefix("builtins.")
        if name in EXPORTED_BUILTINS:
            return name
    return None


# itertools functions (the eager functions build lists; count, cycle, repeat, and islice are lazy iterators)
ITERTOOLS = {
    "itertools.starmap",
    "itertools.takewhile",
    "itertools.permutations",
    "itertools.combinations",
    "itertools.combinations_with_replacement",
    "itertools.product",
    "itertools.accumulate",
    "itertools.groupby",
    "itertools.chain",
    "itertools.chain.from_iterable",
    "itertools.pairwise",
    "heapq.merge",  # heapq.merge also builds the result eagerly as a list
    "itertools.zip_longest",
    "itertools.compress",
    "itertools.count",
    "itertools.cycle",
    "itertools.repeat",
    "itertools.islice",
}

# operator functions. Arithmetic can be called directly or passed as a function to key= etc.; others only as function values.
OPERATOR_BINARY = {
    "operator.add": "Add",
    "operator.sub": "Sub",
    "operator.mul": "Mult",
    "operator.truediv": "Div",
    "operator.floordiv": "FloorDiv",
    "operator.mod": "Mod",
    "operator.and_": "BitAnd",
    "operator.or_": "BitOr",
    "operator.xor": "BitXor",
    "operator.lshift": "LShift",
    "operator.rshift": "RShift",
}
OPERATOR_COMPARE = {
    "operator.lt": "Lt",
    "operator.le": "LtE",
    "operator.gt": "Gt",
    "operator.ge": "GtE",
    "operator.eq": "Eq",
    "operator.ne": "NotEq",
}
OPERATOR_OTHER = {"operator.neg", "operator.itemgetter", "operator.attrgetter"}

# functions rewritten to sorted(...)[:n] (heapq.nsmallest(n, it, key=k) equals sorted(it, key=k)[:n]; nlargest uses reverse=True)
SORTED_SLICE_FUNCS = {"heapq.nsmallest", "heapq.nlargest"}

# copy functions (the result type equals the argument type)
COPYFUNCS = {"copy.copy", "copy.deepcopy"}


# os.getenv has a return type that depends on the default, so its type and code generation are written separately
OS_GETENV = "os.getenv"
SPECIAL_NATIVE_FUNCS = {OS_GETENV, "atexit.register", "sys.exit"}

# names usable only as decorators (memo.py rewrites their use sites)
DECORATOR_ONLY = {
    "functools.lru_cache",
    "functools.cache",
    "functools.cmp_to_key",
}

# fractions classes (calls that construct the type)

# collections classes (calls that construct the type)
CTORS = {
    "collections.defaultdict",
    "collections.Counter",
    "collections.deque",
    "queue.deque",
}


# Functions whose result depends on element types: path -> C++ function name.
GENERIC: dict[str, str] = {
    "functools.reduce": "Reduce",
    "builtins.zip_star": "ZipStar",
}


def star_names(module: str) -> list[str]:
    """Supported names introduced by `from module import *` (from `module.name` entries with exactly one name)."""
    if module == "builtins":
        return sorted(EXPORTED_BUILTINS)
    tables = (
        DECORATOR_ONLY,
        LIBS.consts,
        GENERIC,
        CTORS,
        ITERTOOLS,
        OPERATOR_BINARY,
        OPERATOR_COMPARE,
        OPERATOR_OTHER,
        COPYFUNCS,
        SORTED_SLICE_FUNCS,
        LIBS.funcs.keys(),
        SPECIAL_NATIVE_FUNCS,
    )
    prefix = module + "."
    names = {
        p[len(prefix) :]
        for t in tables
        for p in t
        if p.startswith(prefix) and "." not in p[len(prefix) :]
    }
    return sorted(names)


def is_known(path: str) -> bool:
    return (
        qualified_builtin(path) is not None
        or path in DECORATOR_ONLY
        or path in LIBS.consts
        or path in MODULE_PATHS
        or path in GENERIC
        or path in CTORS
        or path in ITERTOOLS
        or path in OPERATOR_BINARY
        or path in OPERATOR_COMPARE
        or path in OPERATOR_OTHER
        or path in COPYFUNCS
        or path in SORTED_SLICE_FUNCS
        or path in LIBS.funcs
        or path in SPECIAL_NATIVE_FUNCS
    )
