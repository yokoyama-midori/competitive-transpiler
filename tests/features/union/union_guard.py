# Union dispatch in an early-return guard uses arm variables of container arms.
import sys

n = len(sys.argv)
x = [1, 2] if n > 3 else (3, 4)
s = {"a": 1} if n > 3 else [5, 6]


def first_or_neg(values):
    if len(values) == 0:
        return -1
    return values[0]


def item_or_neg(values):
    if len(values) == 0:
        return -1
    for v in values:
        return v
    return -1


print(first_or_neg(x), item_or_neg(s))
