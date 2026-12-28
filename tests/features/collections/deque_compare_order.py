# Deque ordering comparisons and operations that compare deque values.
from collections import deque

a = deque([1, 2])
b = deque([1, 3])
c = deque([1, 2])
print(a < b, a <= b, a > b, a >= b, a == b, a != b)
print(a < c, a <= c, a > c, a >= c, a == c, a != c)
print(a < deque([1, 2, 0]), deque([1, 2, 0]) > a)
print(deque([2]) < a, a < deque([2]))
print(deque([]) < deque([0]), deque([]) <= deque([]), deque([]) < deque([]))
print(deque([1, 2], 2) == deque([1, 2]), deque([1, 2], 2) <= deque([1, 2]))
print(min(a, b), max(a, b))
print(min([b, a, c]), max([b, a, c]))
print(sorted([b, a, deque([1]), c]))
q = deque([deque([2]), deque([1])])
r = deque([deque([1]), deque([2])])
print(q < r, q == r, max(q, r))
p = deque([[2], [1, 9]])
s = deque([[1, 9], [2]])
print(p < s, p <= s, p > s, p >= s)
print([deque([2])] < [deque([1])], (deque([1]),) < (deque([2]),))
d = {"x": deque([2]), "y": deque([1])}
print(min(d, key=d.get), max(d, key=d.get), sorted(d, key=d.get))
