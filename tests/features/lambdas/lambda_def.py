import sys

input = lambda: sys.stdin.readline().rstrip()
ii = lambda: int(input())
mi = lambda: map(int, input().split())
li = lambda: list(mi())
add = lambda a, b: a + b
sq = lambda x: x * x
list2d = lambda h, w, v: [[v] * w for _ in range(h)]
MOD = 10**9 + 7
mulmod = lambda a, b: a * b % MOD
dist = lambda p, q: abs(p[0] - q[0]) + abs(p[1] - q[1])

n = ii()
a = li()
x, y = mi()
print(n, a, x, y, add(x, y), sq(add(x, 1)))
g = list2d(2, 3, 7)
g[0][1] = 0
print(g, mulmod(10**9, 10**9), dist((1, 2), (4, 6)))
print(sorted(a, key=sq), list(map(sq, a)))
