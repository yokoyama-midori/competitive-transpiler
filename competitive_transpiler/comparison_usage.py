"""Track container operators instantiated by generated C++ comparisons."""

from __future__ import annotations

import ast

from .types import (
    BOOL,
    BOTTOM,
    FLOAT,
    INT,
    TDeque,
    TDict,
    TIter,
    TList,
    TSet,
    TTuple,
    TUnion,
    TVTuple,
    Type,
    unopt,
)

EQUALITY = frozenset({"LIST_EQUAL", "LIST_MIXED", "DICT_EQUAL", "SET_COMPARE"})
ORDERING = frozenset({"LIST_ORDER", "SET_COMPARE"})
COMPARISON_GROUPS = EQUALITY | ORDERING


class ComparisonUsage:
    def __init__(self) -> None:
        self.groups: set[str] = set()

    def note(
        self, t: Type, *, order: bool = False, mixed: bool = False
    ) -> None:
        """Follow comparisons performed by the container and STL operators."""
        t = unopt(t)
        if t == BOTTOM:
            self.groups.update(ORDERING if order else EQUALITY)
        elif isinstance(t, TUnion):
            for arm in t.arms:
                self.note(arm, order=order, mixed=True)
        elif isinstance(t, TTuple):
            for item in t.elems:
                self.note(item, order=order, mixed=mixed)
        elif isinstance(t, (TList, TDeque, TVTuple)):
            if isinstance(t, TList):
                self.groups.add("LIST_ORDER" if order else "LIST_EQUAL")
                if mixed and not order:
                    self.groups.add("LIST_MIXED")
            self.note(t.elem, order=order, mixed=mixed)
        elif isinstance(t, TDict):
            self.groups.add("DICT_EQUAL")
            self.note(t.val)
        elif isinstance(t, TSet):
            self.groups.add("SET_COMPARE")

    def search(self, container: Type, value: Type) -> None:
        """Membership and index/count/remove compare elements, not the container."""
        t = unopt(container)
        if isinstance(t, TUnion):
            for arm in t.arms:
                self.search(arm, value)
        elif isinstance(t, (TList, TDeque, TIter, TVTuple, TSet)):
            self.pair(t.elem, value)
        elif isinstance(t, TTuple):
            for item in t.elems:
                self.pair(item, value)
        elif isinstance(t, TDict):
            self.pair(t.key, value)
        else:
            self.note(value, mixed=True)

    def compare(self, op: ast.cmpop, left: Type, right: Type) -> None:
        if isinstance(op, (ast.Is, ast.IsNot)):
            return
        if isinstance(op, (ast.In, ast.NotIn)):
            self.search(right, left)
            return
        self.pair(left, right, order=not isinstance(op, (ast.Eq, ast.NotEq)))

    def pair(self, left: Type, right: Type, *, order: bool = False) -> None:
        a, b = unopt(left), unopt(right)
        if not order and isinstance(a, TList) and isinstance(b, TList):
            x, y = a.elem, b.elem
            while isinstance(x, TList) and isinstance(y, TList):
                x, y = x.elem, y.elem
            if x != y and x in (INT, BOOL, FLOAT) and y in (INT, BOOL, FLOAT):
                self.groups.add("LIST_MIXED")
                return
        self.note(a, order=order, mixed=a != b)
        if a != b:
            self.note(b, order=order, mixed=True)
            # TupleCmp compares the common prefix with < even for equality.
            if (
                isinstance(a, TTuple)
                and isinstance(b, TTuple)
                and len(a.elems) != len(b.elems)
            ):
                self.note(a, order=True)
                self.note(b, order=True)

    def finish(self, roots: set[str], modules: list[str]) -> set[str]:
        # Hash table lookups can compare frozen sets even without a Python
        # comparison. Key callbacks and generic algorithms can also compare
        # values whose types are only available inside a C++ template.
        if roots & {"FrozenSet", "MakeFrozenSet", "IsSubset"}:
            self.groups.add("SET_COMPARE")
        if roots & {"GroupBy", "GroupByKey", "IterUntil"}:
            self.groups.update(EQUALITY)
        if (
            roots & {"SortBy", "SortedBy", "MinBy", "MaxBy"}
            or "heapq_bisect" in modules
            or "queue" in modules
        ):
            self.groups.update(ORDERING)
        if "set" not in modules:
            self.groups.discard("SET_COMPARE")
        if "dict" not in modules:
            self.groups.discard("DICT_EQUAL")
        return self.groups
