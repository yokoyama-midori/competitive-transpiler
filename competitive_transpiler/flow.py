"""Type compatibility checks: whether a value type can be passed as-is to the receiving side (variable, argument, return value, container element).

list / dict / set share their contents by reference. An empty container with an undecided element type (`a = []`)
is eventually assumed to hold int (`fill_default`), but if another expression referring to the same object is
decided to be `list[str]`, the generated C++ types differ. Emitting that directly would produce a g++ error that
users cannot interpret. This check turns the mismatch into a compile error with a line number.
"""

from __future__ import annotations

from .types import (
    BOOL, FLOAT, INT, NONE, TClass, TDeque, TDict, TIter, TList, TOpt, TSet, TTuple, TUnion, TVTuple, Type, fill_default, is_subclass, unopt,
)

CONTAINERS = (TList, TDict, TSet, TDeque, TTuple, TVTuple, TIter)


def family(t: Type):
    """The container kind (list, dict, etc.), or None if not a container."""
    t = unopt(t)
    return next((k for k in CONTAINERS if isinstance(t, k)), None)


def emitted(t: Type) -> Type:
    """The type emitted to C++ (undecided elements are assumed to be int)."""
    d = fill_default(t)
    return t if d is None else d


def compatible(s: Type, d: Type, by_value: bool = True) -> bool:
    """Whether a value of type s can be passed as-is to a place of type d (conversions such as int to float are allowed).

    by_value: positions passed by value (a variable itself, tuple elements). A value can be converted to a union containing it as an arm.
    In element positions of list and similar, the contents are shared, so mismatched element types cannot be passed."""
    if s == d or s == NONE or d == NONE:  # a None-only type is not yet decided (or is a hint for the destination), so do not check
        return True
    if by_value and isinstance(d, TUnion) and (s in d.arms or (isinstance(s, TUnion) and all(a in d.arms for a in s.arms))):
        return True
    if isinstance(d, TOpt):
        return s == NONE or compatible(unopt(s), d.inner)
    if isinstance(s, TOpt):
        return compatible(s.inner, d)  # unwrapping is checked by another mechanism
    if s in (INT, BOOL, FLOAT) and d in (INT, BOOL, FLOAT):
        return True
    if s == NONE and isinstance(d, TClass):
        return True
    if isinstance(s, TClass) and isinstance(d, TClass):
        return is_subclass(s.name, d.name)  # a derived-class value can be stored in a base-class variable
    if isinstance(s, TTuple) and isinstance(d, TTuple):
        # The type of a tuple target (`(p, q), r = [1, 2], 3`) is a hint for unpacking, so different element kinds (list vs tuple) are ignored
        return len(s.elems) == len(d.elems) and all(
            compatible(a, b, by_value) or (family(a) is not None and family(b) is not None and family(a) is not family(b))
            for a, b in zip(s.elems, d.elems))
    if isinstance(s, (TTuple, TVTuple)) and isinstance(d, (TTuple, TVTuple)):
        return by_value or type(s) is type(d)  # in element positions, tuple cannot be passed as tuple[T, ...] without rebuilding it
    for kind in (TList, TSet, TDeque, TIter):
        if isinstance(s, kind) and isinstance(d, kind):
            return compatible(s.elem, d.elem, False)
    if isinstance(s, TDict) and isinstance(d, TDict):
        return compatible(s.key, d.key, False) and compatible(s.val, d.val, False)
    return False


def mismatch(src: Type, dst: Type) -> bool:
    """Element-type mismatch for containers of the same kind (list vs list, dict vs dict, etc.).

    Other combinations are ignored. An expression's "expected type" may be a hint for deciding an empty literal's type, as with s in `x in s`,
    rather than the value's destination; kind differences there are not mismatches."""
    s, d = unopt(emitted(src)), unopt(emitted(dst))
    return any(isinstance(s, k) and isinstance(d, k) for k in CONTAINERS) and not compatible(s, d)
