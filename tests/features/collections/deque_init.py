from collections import deque

a = deque([1, 2, 3])
b = deque("abc")
c = deque(range(4))
d = deque([(0, 0), (1, 2)])
e = deque([x * 2 for x in range(3)])
print(a, b, c, d, e)
x, y = d.popleft()
print(x, y, d)
for v in a:
    print(v, end=" ")
print()
print([v * 2 for v in a], list(reversed(list(a))), a.copy())
alias = a
alias.append(9)
print(a, len(a))
f = deque([1.5, 2.5])
f.append(3.5)
print(f)
g = deque([[1], [2, 3]])
g[0].append(5)
print(g, g.pop())
