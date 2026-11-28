import typing
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple, TypeVar, Union

T = TypeVar("T")


class Node:
    def __init__(self, value: int, nxt: Optional["Node"] = None) -> None:
        self.value = value
        self.nxt = nxt


def total(items: Sequence[int]) -> int:
    return sum(items)


def first(items: Iterable[Any], default: Any = None) -> Any:
    for x in items:
        return x
    return default


def apply(fn: Callable[[int], int], x: int) -> int:
    return fn(x)


def pairs(n: int) -> typing.List[Tuple[int, int]]:
    return [(i, i * i) for i in range(n)]


def head(node: Node) -> "int":
    return node.value


def either(x: Union[int, str]) -> str:
    return str(x)


def maybe(x: int | None = None) -> int:
    return 0 if x is None else x


def raw(a: list, b: dict, c: set, d: tuple) -> int:
    return len(a) + len(b) + len(c) + len(d)


def ident(x: T) -> T:
    return x


print(total([1, 2, 3]), first([7, 8]), apply(lambda v: v + 1, 4))
print(pairs(3), head(Node(5, Node(6))), either(3), either(40))
print(maybe(), maybe(4), raw([1], {1: 2}, {3}, (4, 5)), ident(9))
table: Dict[str, List[int]] = {"a": [1, 2]}
print(table)
