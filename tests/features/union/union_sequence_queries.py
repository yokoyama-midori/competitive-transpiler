# Reuse each numeric query across math, binary search and membership tests.
from bisect import bisect_left, bisect_right
from math import isfinite


def probe(x, values, allowed):
    print(isfinite(x), bisect_left(values, x), bisect_right(values, x), x in allowed)


values = [0, 1.5, 2, 2, float("inf")]
for index, x in enumerate([0, 1.5, 2, float("inf")]):
    allowed = {0, 2} if index % 2 == 0 else [1.5]
    probe(x, values, allowed)
