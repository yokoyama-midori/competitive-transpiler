# Transpiler option: --bigint
# Use huge integers in lists, dict keys and values, sets,
# tuples, Optional, unions, Counter, deque, heapq, bisect,
# and sorted.
import bisect
import heapq
from collections import Counter, defaultdict, deque

big = [3 ** 50, -(7 ** 30), 1 << 70, (1 << 62) + 1, 5, 0, -(1 << 63) - 9, 10 ** 25]

# Lists, slicing, and methods
xs = list(big)
xs.append(2 ** 100)
xs.insert(2, -(2 ** 90))
print(xs[2], xs[-1], xs[1:4], xs.index(5), xs.count(5), len(xs), 5 in xs, 2 ** 100 in xs, (2 ** 100) + 1 in xs)
xs.sort()
print(xs[0], xs[-1], sorted(xs, reverse=True)[:2], min(xs), max(xs), sum(xs))
xs.remove(5)
print(xs.pop(), xs.pop(0), len(xs), xs == sorted(xs), xs[::-1][:2])

# Dicts (huge integers as both keys and values)
d = {x: x * 2 for x in big}
print(d[1 << 70], d.get(5), d.get(6, -1), (1 << 70) in d, len(d), sum(d.values()) % 1000003, sorted(d)[:2])
d[3 ** 50] += 1
del d[0]
print(d[3 ** 50] - 2 * 3 ** 50, len(d), list(d.items())[:2])

# Sets
s = set(big) | {2 ** 70 + 3}
print(len(s), (1 << 70) in s, (1 << 70) + 1 in s, sorted(s)[:3], len(s & set(big[:3])), len(s - set(big)))

# Tuples, including tuples used as dict keys
t = (3 ** 50, 5, -(2 ** 80))
print(t, t[2], t < (3 ** 50, 6, 0), {t: 1}[(3 ** 50, 5, -(2 ** 80))], max([t, (3 ** 50, 5, 0)]))

# Optional, and comparison with None
def f(n):
    return n * n if n > 0 else None

r = [f(x) for x in big]
print(r[0], r[1], r[2], [v is None for v in r])

# Union types (int/str and int/float)
u = [2 ** 70, "a", 5, "b"]
print(u, [type(v).__name__ for v in u], sorted([v for v in u if isinstance(v, int)]))
w = [2 ** 70, 1.5, 2, 0.25]
print(w, sorted(w), max(w), min(w), sum(w), [v == 2 ** 70 for v in w])

# Counter, defaultdict, deque, heapq, bisect
c = Counter([2 ** 70, 5, 2 ** 70, 3 ** 50])
print(c[2 ** 70], c.most_common(1), len(c), sorted(c))
dd = defaultdict(int)
for x in big + big[:3]:
    dd[x] += x
print(dd[3 ** 50] % 1000003, len(dd))
q = deque(big)
q.appendleft(-(3 ** 70))
print(q[0], q.pop(), q.popleft(), len(q))
h = list(big)
heapq.heapify(h)
print([heapq.heappop(h) for _ in range(3)], heapq.nlargest(2, big), heapq.nsmallest(2, big))
a = sorted(big)
print(bisect.bisect_left(a, 5), bisect.bisect_right(a, 10 ** 25), bisect.bisect(a, -(1 << 64)))
bisect.insort(a, 2 ** 65)
print(a)

# Comprehensions, zip, enumerate, dict comprehensions, and
# range arguments.
print([x for x in big if x > 0][:3], list(zip(big, big[1:]))[:2], list(enumerate(big))[:2][1][1])
print(len(range(0, 10 ** 20, 10 ** 18)), list(range(10 ** 20, 10 ** 20 + 3)), (10 ** 20 + 2) in range(10 ** 20, 10 ** 20 + 3))
