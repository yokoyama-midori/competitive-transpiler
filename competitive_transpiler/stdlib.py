"""標準ライブラリ（sys、math）のうち、対応している関数と定数の表。

関数の仕様は (最小引数数, 最大引数数, 引数の種類, 戻り値の型, C++ の呼び出しの書式) です。
引数の種類は次のとおりです（最大引数数を超える分は、最後の種類を繰り返します）。
  "int": 整数（bool は int に直す） / "num": 数値（double に直す） / "str": 文字列
書式の {0}、{1} は変換済みの引数で、{*} はすべての引数をカンマで連結したものです。
"""

from __future__ import annotations

from .libs import LIBS
from .types import BOOL, BYTES, FLOAT, INT, NONE, STR, TDict, TList, TTuple, Type

SUPPORTED_MODULES = ("atexit", "builtins", "sys", "math", "heapq", "bisect", "collections", "functools", "itertools", "operator",
                     "time", "copy", "random", "fractions", "os", "string", "io", "pprint") + tuple(LIBS.modules)
# import だけを読み飛ばす（型注釈にしか使われない）モジュール
IGNORED_MODULES = ("typing", "__future__", "abc")

# モジュールとして扱う名前（`from sys import stdin` や `sys.stdin.readline` の途中の名前）
MODULE_PATHS = {"atexit", "builtins", "sys", "sys.stdin", "sys.stdout", "sys.stderr", "sys.stdin.buffer", "sys.stdout.buffer", "math", "heapq", "bisect", "collections", "functools", "itertools", "itertools.chain", "operator", "time", "copy", "random", "fractions", "os", "os.path", "string", "io", "pprint"} | LIBS.module_paths

BUILTINS = {
    "print", "input", "pow", "repr", "ord", "chr", "format", "filter", "tuple", "hash", "iter", "next", "divmod", "__nn", "bin", "oct", "hex", "int", "float", "str", "bool", "len", "abs", "round", "min", "max", "sum",
    "sorted", "reversed", "list", "range", "any", "all", "map", "enumerate", "zip",
    "set", "dict", "isinstance", "bytearray", "bytes", "memoryview", "ascii", "slice", "callable", "type", "__type_is",
}


EXPORTED_BUILTINS = {name for name in BUILTINS if not name.startswith("__")} | {"open"}


def qualified_builtin(path: str | None) -> str | None:
    if path is not None and path.startswith("builtins."):
        name = path.removeprefix("builtins.")
        if name in EXPORTED_BUILTINS:
            return name
    return None


# itertools の関数（結果は、すべて list として先に作る。無限に続く count、cycle、repeat は未対応）
ITERTOOLS = {
    "itertools.permutations", "itertools.combinations", "itertools.combinations_with_replacement",
    "itertools.product", "itertools.accumulate", "itertools.groupby", "itertools.chain",
    "itertools.chain.from_iterable", "itertools.pairwise", "heapq.merge",  # heapq.merge も、結果を list として先に作る
}

# operator の関数。算術は直接呼べて、関数として key= などにも渡せる。それ以外は、関数として渡す形のみ。
OPERATOR_BINARY = {
    "operator.add": "Add", "operator.sub": "Sub", "operator.mul": "Mult", "operator.truediv": "Div",
    "operator.floordiv": "FloorDiv", "operator.mod": "Mod",
    "operator.and_": "BitAnd", "operator.or_": "BitOr", "operator.xor": "BitXor",
    "operator.lshift": "LShift", "operator.rshift": "RShift",
}
OPERATOR_COMPARE = {
    "operator.lt": "Lt", "operator.le": "LtE", "operator.gt": "Gt", "operator.ge": "GtE",
    "operator.eq": "Eq", "operator.ne": "NotEq",
}
OPERATOR_OTHER = {"operator.neg", "operator.itemgetter"}

# sorted(...)[:n] に書き換える関数（heapq.nsmallest(n, it, key=k) は、sorted(it, key=k)[:n] と同じ。nlargest は、reverse=True）
SORTED_SLICE_FUNCS = {"heapq.nsmallest", "heapq.nlargest"}

# copy の関数（結果の型は、引数の型と同じ）
COPYFUNCS = {"copy.copy", "copy.deepcopy"}


# os.getenv は、戻り値の型が既定値で変わるので、型と生成は個別に書く
OS_GETENV = "os.getenv"
SPECIAL_NATIVE_FUNCS = {OS_GETENV, "atexit.register"}

# デコレータとしてだけ使える名前（memo.py が、使う箇所を書き換える）
DECORATOR_ONLY = {"functools.lru_cache", "functools.cache", "functools.cmp_to_key"}

# fractions のクラス（型を作る呼び出し）

# collections のクラス（型を作る呼び出し）
CTORS = {"collections.defaultdict", "collections.Counter", "collections.deque"}


# 要素の型に依存するため、FUNCS の表では書けない関数（型推論と生成は個別に書く）。パス -> C++ の関数名
GENERIC: dict[str, str] = {
    "functools.reduce": "Reduce", "builtins.zip_star": "ZipStar",
}

# (最小, 最大, 引数の種類, 戻り値の型, 書式)。最大が None なら個数に上限なし
FUNCS: dict[str, tuple[int, int | None, str, Type, str]] = {
    "sys.exit": (0, 1, "exit", NONE, ""),  # 引数は、int、str、None（型と生成は個別に書く）
}

# 定数: パス -> (型, C++ の式)
CONSTS: dict[str, tuple[Type, str]] = {
    "os.environ": (TDict(STR, STR), "rt::Environ()"),
}
CONSTS.update(LIBS.consts)


def star_names(module: str) -> list[str]:
    """`from module import *` が持ち込む、対応済みの名前（`module.名前` のうち、名前が 1 つだけのもの）。"""
    if module == "builtins":
        return sorted(EXPORTED_BUILTINS)
    tables = (DECORATOR_ONLY, FUNCS, CONSTS, GENERIC, CTORS, ITERTOOLS, OPERATOR_BINARY, OPERATOR_COMPARE, OPERATOR_OTHER,
              COPYFUNCS, SORTED_SLICE_FUNCS, LIBS.funcs.keys(), SPECIAL_NATIVE_FUNCS)
    prefix = module + "."
    names = {p[len(prefix):] for t in tables for p in t if p.startswith(prefix) and "." not in p[len(prefix):]}
    return sorted(names)


def is_known(path: str) -> bool:
    return (qualified_builtin(path) is not None or path in DECORATOR_ONLY or path in FUNCS or path in CONSTS or path in MODULE_PATHS or path in GENERIC or path in CTORS
            or path in ITERTOOLS or path in OPERATOR_BINARY or path in OPERATOR_COMPARE or path in OPERATOR_OTHER
            or path in COPYFUNCS or path in SORTED_SLICE_FUNCS or path in LIBS.funcs or path in SPECIAL_NATIVE_FUNCS)
