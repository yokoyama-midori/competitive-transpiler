# bisect with union list elements or a union search value: numbers
# compare by value, and incompatible arms raise TypeError.
import bisect
from collections import deque


def probe(flag):
    if flag:
        return 2
    return 2.5


def label(flag):
    if flag:
        return 2
    return "a"


values = [1, 2.5, 3, 4.5, 5]
for flag in (True, False):
    x = probe(flag)
    print(
        bisect.bisect_left(values, x),
        bisect.bisect_right(values, x),
        bisect.bisect(values, x),
    )
print(bisect.bisect_left(values, 3, 1, 4), bisect.bisect_right(values, 3, 1, 4))
print(bisect.bisect_left(values, 4.5), bisect.bisect_right(values, 4.5))

fixed = [1, 3, 5, 7]
for flag in (True, False):
    x = probe(flag)
    print(bisect.bisect_left(fixed, x), bisect.bisect_right(fixed, x))

mixed = [1, 2.5, 4, 5.5]
bisect.insort(mixed, 3)
bisect.insort_left(mixed, 2)
bisect.insort_right(mixed, 4.5)
print(mixed)

empty = []
for flag in (True, False):
    bisect.insort(empty, probe(flag))
print(empty)

d = deque()
d.append(1)
d.append(2.5)
d.append(4)
print(bisect.bisect_left(d, probe(False)), bisect.bisect_right(d, 2))
bisect.insort(d, probe(True))
print(d)

try:
    print(bisect.bisect_left(fixed, label(False)))
except TypeError as e:
    print(type(e).__name__, str(e))

# An int and a float near 2**53 compare exactly.
precise = [2**53 + 1, 2**53 + 2, 2**53 + 3]


def precise_key(n, as_float):
    if as_float:
        return float(n)
    return n


for n, as_float in ((2**53 + 2, True), (2**53 + 4, True), (2**53 + 4, False)):
    x = precise_key(n, as_float)
    print(bisect.bisect_left(precise, x), bisect.bisect_right(precise, x))
