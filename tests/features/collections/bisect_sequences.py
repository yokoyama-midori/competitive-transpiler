import bisect
from bisect import bisect_left, bisect_right, insort, insort_left, insort_right
from collections import deque

fixed = (1, 3, 3, 5, 8)
print(bisect_left(fixed, 3), bisect_right(fixed, 3), bisect.bisect(fixed, 3))
print(
    bisect_left(fixed, 0),
    bisect_right(fixed, 100),
    bisect_left(fixed, 4),
    bisect_right(fixed, 8),
)
print(
    bisect_left(fixed, 3, 2),
    bisect_right(fixed, 3, 0, 2),
    bisect_left(fixed, 5, 1, 3),
)
print(bisect_left(fixed, 3, 4, 4), bisect_left(fixed, 3, 9))

variable = tuple([1, 3, 3, 5, 8])
print(
    bisect_left(variable, 3),
    bisect_right(variable, 3),
    bisect.bisect(variable, 3),
)
print(
    bisect_left(variable, 3, 2),
    bisect_right(variable, 3, 0, 2),
    bisect_left(variable, 5, 1, 3),
)
print(bisect_left(variable, 3, 4, 4), bisect_left(variable, 3, 9))

text = ("b", "d", "f")
print(bisect_left(text, "e"), bisect_right(text, "d"))

pairs = ((1, 2), (3, 4))
print(bisect_right(pairs, (1, 5)), bisect_left(pairs, (3, 0)))
var_pairs = tuple([(1, 2), (3, 4)])
print(bisect_right(var_pairs, (1, 5)), bisect_left(var_pairs, (3, 0)))

d = deque([1, 3, 3, 5, 8])
print(bisect_left(d, 3), bisect_right(d, 3), bisect.bisect(d, 3))
print(
    bisect_left(d, 0),
    bisect_right(d, 100),
    bisect_left(d, 4),
    bisect_right(d, 8),
)
print(bisect_left(d, 3, 2), bisect_right(d, 3, 0, 2), bisect_left(d, 5, 1, 3))
print(bisect_left(d, 3, 4, 4), bisect_left(d, 3, 9))
insort(d, 4)
insort_left(d, 3)
insort_right(d, 3)
print(d)

bounded = deque([1, 5], maxlen=4)
insort(bounded, 3)
insort_left(bounded, 2)
print(bounded)

full = deque([1, 3], maxlen=2)
try:
    insort(full, 2)
except IndexError as e:
    print(e)

try:
    bisect_left(fixed, 3, 0, 10)
except IndexError as e:
    print(e)
try:
    bisect_left(variable, 3, 0, 10)
except IndexError as e:
    print(e)
try:
    bisect_left(d, 3, 0, 20)
except IndexError as e:
    print(e)

words = deque(["b", "d"])
insort(words, "c")
print(words, bisect_left(words, "c"))

small = []
for x in [5, 1, 4, 1]:
    bisect.insort(small, x)
print(small)
