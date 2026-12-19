"""Shared iterable shapes. Only inference may activate a user-defined method."""

from collections.abc import Callable

from .libs import LIBS
from .types import (
    BOTTOM,
    BYTES,
    INT,
    STR,
    TArray,
    TClass,
    TDeque,
    TDict,
    TIter,
    TList,
    TRange,
    TSet,
    TTuple,
    TUnion,
    TVTuple,
    Type,
    union_merge,
    unopt,
)
from .unions import lacks


def iterable_type(
    t: Type, class_iter: Callable[[TClass], TList | None]
) -> TList | None:
    t = unopt(t)
    if isinstance(t, TUnion):
        elem: Type = BOTTOM
        for arm in t.arms:
            lv = iterable_type(arm, class_iter)
            if lv is None:
                if lacks(arm, "__iter__"):
                    continue  # Non-iterable numeric arms raise TypeError at runtime.
                return None
            elem = lv.elem if elem == BOTTOM else union_merge(elem, lv.elem)
        if elem == BOTTOM and all(lacks(a, "__iter__") for a in t.arms):
            return None
        return TList(elem)
    if isinstance(t, TClass):
        return class_iter(t)
    if isinstance(t, TRange):
        return TList(INT)
    if isinstance(t, TList):
        return TList(t.elem) if isinstance(t, TArray) else t
    if isinstance(t, (TSet, TDeque, TVTuple, TIter)):
        return TList(t.elem)
    if isinstance(t, TDict):
        return TList(t.key)
    if t == STR:
        return TList(STR)
    if t in LIBS.iterables:
        return TList(LIBS.iterables[t])
    if t == BYTES:
        return TList(INT)
    if isinstance(t, TTuple):
        elem: Type = BOTTOM
        for e in t.elems:
            if e != BOTTOM:
                elem = e if elem == BOTTOM else union_merge(elem, e)
        return TList(elem)
    return None
