# collections.deque accepts a union of iterable types and nested union elements.
import sys
from collections import deque

flag = len(sys.argv) > 3

x = [1, 2, 3] if flag else (4, 5, 6)
q = deque(x)
q.append(7)
print(list(q), len(q), q[0], q[-1])

mixed = []
mixed.append(1 if flag else "s")
mixed.append(2 if flag else "t")
q2 = deque(mixed)
q2.appendleft(0 if flag else "u")
print(list(q2))

qs = [["A", "E"], ["B"], ["C"]]
for i in range(len(qs)):
    qs[i] = deque(qs[i])
for i in range(5):
    qs[(i + 1) % len(qs)].append(qs[i % len(qs)].popleft())
for row in qs:
    print("".join(row))
