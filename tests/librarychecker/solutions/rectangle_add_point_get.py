# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/rectangle_add_point_get
import sys
from bisect import bisect_left, bisect_right

input = sys.stdin.readline

n, q = map(int, input().split())
ops = []
for _ in range(n):
    l, d, r, u, w = map(int, input().split())
    ops.append((0, l, d, r, u, w))
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        ops.append((0, int(t[1]), int(t[2]), int(t[3]), int(t[4]), int(t[5])))
    else:
        ops.append((1, int(t[1]), int(t[2]), 0, 0, 0))

# 長方形への加算を、2 次元の差分（4 点への加算）にして、点の値を、左下の全体の和として求める。
# 2 次元 Fenwick 木。外側の節点ごとに、内側の座標をオフラインで集める
points = []
for op in ops:
    if op[0] == 0:
        _, l, d, r, u, w = op
        points.append((l, d))
        points.append((r, d))
        points.append((l, u))
        points.append((r, u))
xs = sorted(set(x for x, _ in points))
nx = len(xs)
ylists = [[] for _ in range(nx + 1)]
for x, y in points:
    i = bisect_left(xs, x) + 1
    while i <= nx:
        ylists[i].append(y)
        i += i & -i
for i in range(1, nx + 1):
    ylists[i] = sorted(set(ylists[i]))
inner = [[0] * (len(ylists[i]) + 1) for i in range(nx + 1)]


def point_add(x, y, w):
    i = bisect_left(xs, x) + 1
    while i <= nx:
        ys = ylists[i]
        tree = inner[i]
        j = bisect_left(ys, y) + 1
        size = len(ys)
        while j <= size:
            tree[j] += w
            j += j & -j
        i += i & -i


def prefix_sum(x, y):
    i = bisect_right(xs, x)
    s = 0
    while i > 0:
        ys = ylists[i]
        tree = inner[i]
        j = bisect_right(ys, y)
        while j > 0:
            s += tree[j]
            j -= j & -j
        i -= i & -i
    return s


out = []
for index, op in enumerate(ops):
    if op[0] == 0:
        _, l, d, r, u, w = op
        point_add(l, d, w)
        point_add(r, d, -w)
        point_add(l, u, -w)
        point_add(r, u, w)
    elif index >= n:
        out.append(prefix_sum(op[1], op[2]))
print("\n".join(map(str, out)))
