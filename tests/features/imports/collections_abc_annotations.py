from __future__ import annotations

import collections.abc as cabc
import collections.abc
from collections.abc import Callable as Fn, Iterable, Iterator, Mapping, Sequence


def take(values: Iterable[int], fn: Fn[[int], int]) -> Iterator[int]:
    for value in values:
        yield fn(value)


def total(values: cabc.Sequence[int], lookup: collections.abc.Mapping[str, int]) -> int:
    return sum(values) + lookup["x"]


print(list(take([1, 2, 3], abs)))
print(total([1, 2], {"x": 4}))
