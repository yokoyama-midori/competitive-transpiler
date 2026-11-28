# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/point_add_rectangle_sum
import sys

input = sys.stdin.readline

from bisect import bisect_left

n, q = map(int, input().split())
ops = []
for _ in range(n):
    x, y, w = map(int, input().split())
    ops.append((0, x, y, w, 0))
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        ops.append((0, int(t[1]), int(t[2]), int(t[3]), 0))
    else:
        ops.append((1, int(t[1]), int(t[2]), int(t[3]), int(t[4])))

# 2 次元 Fenwick 木。外側の節点ごとに、内側の座標をオフラインで集める
xs = sorted(set(op[1] for op in ops if op[0] == 0))
nx = len(xs)
ylists = [[] for _ in range(nx + 1)]
for op in ops:
    if op[0] == 0:
        i = bisect_left(xs, op[1]) + 1
        while i <= nx:
            ylists[i].append(op[2])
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


def below(x, y):
    # x' < x かつ y' < y を満たす点の重みの和
    i = bisect_left(xs, x)
    s = 0
    while i > 0:
        ys = ylists[i]
        tree = inner[i]
        j = bisect_left(ys, y)
        while j > 0:
            s += tree[j]
            j -= j & -j
        i -= i & -i
    return s


out = []
for t, a, b, c, d in ops:
    if t == 0:
        point_add(a, b, c)
    else:
        # 長方形 [l, r) x [d, u) は、4 つの左下の和の組み合わせ
        l, dd, r, u = a, b, c, d
        out.append(below(r, u) - below(l, u) - below(r, dd) + below(l, dd))
print("\n".join(map(str, out)))
