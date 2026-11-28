"""型の整合の検査: 値の型が、その値を受け取る側（変数、引数、戻り値、コンテナの要素）の型へ、そのまま渡せるか。

list / dict / set は、実体を参照で共有する。要素の型が決まっていない空のコンテナ（`a = []`）は、
最終的に int と仮定される（`fill_default`）が、同じ実体を指す別の式が `list[str]` と決まっていると、
生成される C++ の型が食い違う。そのまま出力すると g++ のエラーになり、利用者は原因を読み取れない。
この検査は、食い違いを、行番号付きの変換エラーにする。
"""

from __future__ import annotations

from .types import (
    BOOL, FLOAT, INT, NONE, TClass, TDeque, TDict, TIter, TList, TOpt, TSet, TTuple, TUnion, TVTuple, Type, fill_default, is_subclass, unopt,
)

CONTAINERS = (TList, TDict, TSet, TDeque, TTuple, TVTuple, TIter)


def family(t: Type):
    """コンテナの種類（list、dict など）。コンテナでなければ None。"""
    t = unopt(t)
    return next((k for k in CONTAINERS if isinstance(t, k)), None)


def emitted(t: Type) -> Type:
    """C++ に出力される型（未決定の要素は int と仮定される）。"""
    d = fill_default(t)
    return t if d is None else d


def compatible(s: Type, d: Type, by_value: bool = True) -> bool:
    """型 s の値を、型 d の入れ物へそのまま渡せるか（int から float など、変換が入る場合は、渡せるとみなす）。

    by_value: 値のコピーで渡る位置（変数そのもの、タプルの要素）。値は、それを arm に持つユニオン型に、変換して渡せる。
    list などの要素の位置では、実体を共有するので、要素の型が違うものは、渡せない。
    """
    if s == d or s == NONE or d == NONE:  # None だけの型は、まだ決まっていない（または、渡す先の型の目安）ので、検査しない
        return True
    if by_value and isinstance(d, TUnion) and (s in d.arms or (isinstance(s, TUnion) and all(a in d.arms for a in s.arms))):
        return True
    if isinstance(d, TOpt):
        return s == NONE or compatible(unopt(s), d.inner)
    if isinstance(s, TOpt):
        return compatible(s.inner, d)  # 値の取り出しは、別の仕組みが検査する
    if s in (INT, BOOL, FLOAT) and d in (INT, BOOL, FLOAT):
        return True
    if s == NONE and isinstance(d, TClass):
        return True
    if isinstance(s, TClass) and isinstance(d, TClass):
        return is_subclass(s.name, d.name)  # 派生クラスの値は、基底クラスの変数に入れられる
    if isinstance(s, TTuple) and isinstance(d, TTuple):
        # 代入先のタプル（`(p, q), r = [1, 2], 3`）の型は、分解の目安なので、要素の種類が違う（list と tuple）ものは見ない
        return len(s.elems) == len(d.elems) and all(
            compatible(a, b, by_value) or (family(a) is not None and family(b) is not None and family(a) is not family(b))
            for a, b in zip(s.elems, d.elems))
    if isinstance(s, (TTuple, TVTuple)) and isinstance(d, (TTuple, TVTuple)):
        return by_value or type(s) is type(d)  # list などの要素の位置では、tuple を tuple[T, ...] へ、そのまま渡せない（作り直しが要る）
    for kind in (TList, TSet, TDeque, TIter):
        if isinstance(s, kind) and isinstance(d, kind):
            return compatible(s.elem, d.elem, False)
    if isinstance(s, TDict) and isinstance(d, TDict):
        return compatible(s.key, d.key, False) and compatible(s.val, d.val, False)
    return False


def mismatch(src: Type, dst: Type) -> bool:
    """同じ種類のコンテナ（list どうし、dict どうしなど）の、要素の型の食い違い。

    それ以外の組み合わせは見ない。式の型の「期待される型」には、`x in s` の s のように、値の行き先ではなく、
    空のリテラルの型を決めるための目安として渡されるものがあり、そこでの種類の違いは食い違いではない。
    """
    s, d = unopt(emitted(src)), unopt(emitted(dst))
    return any(isinstance(s, k) and isinstance(d, k) for k in CONTAINERS) and not compatible(s, d)
