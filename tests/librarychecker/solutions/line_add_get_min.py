# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/line_add_get_min
import sys
from bisect import bisect_left

input = sys.stdin.readline

INF = 4 * 10**18

n, q = map(int, input().split())
lines = []
for _ in range(n):
    a, b = map(int, input().split())
    lines.append((a, b))
queries = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        queries.append((0, int(t[1]), int(t[2])))
    else:
        queries.append((1, int(t[1]), 0))

xs = sorted(set(p for t, p, _ in queries if t == 1))
m = len(xs)

# Li Chao 木（座標は、クエリの x を圧縮したもの。区間は両端を含む）
la = [0] * (4 * m + 4)
lb = [INF] * (4 * m + 4)


def insert(a, b):
    node = 1
    l = 0
    r = m - 1
    while True:
        mid = (l + r) // 2
        xm = xs[mid]
        if a * xm + b < la[node] * xm + lb[node]:
            la[node], a = a, la[node]
            lb[node], b = b, lb[node]
        if l == r:
            return
        if a * xs[l] + b < la[node] * xs[l] + lb[node]:
            node = 2 * node
            r = mid
        elif a * xs[r] + b < la[node] * xs[r] + lb[node]:
            node = 2 * node + 1
            l = mid + 1
        else:
            return


def get(x):
    idx = bisect_left(xs, x)
    node = 1
    l = 0
    r = m - 1
    best = la[node] * x + lb[node]
    while l < r:
        mid = (l + r) // 2
        if idx <= mid:
            node = 2 * node
            r = mid
        else:
            node = 2 * node + 1
            l = mid + 1
        v = la[node] * x + lb[node]
        if v < best:
            best = v
    return best


if m > 0:
    for a, b in lines:
        insert(a, b)
out = []
for t, x, y in queries:
    if t == 0:
        if m > 0:
            insert(x, y)
    else:
        out.append(get(x))
print("\n".join(map(str, out)))
