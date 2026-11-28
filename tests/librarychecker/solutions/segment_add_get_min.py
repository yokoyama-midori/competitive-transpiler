# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/segment_add_get_min
import sys
from bisect import bisect_left

input = sys.stdin.readline

INF = 4 * 10**18

n, q = map(int, input().split())
segments = []
for _ in range(n):
    l, r, a, b = map(int, input().split())
    segments.append((l, r, a, b))
queries = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        queries.append((0, int(t[1]), int(t[2]), int(t[3]), int(t[4])))
    else:
        queries.append((1, int(t[1]), 0, 0, 0))

xs = sorted(set(x for t, x, _, _, _ in queries if t == 1))
m = len(xs)

# 区間つき Li Chao 木（座標は、クエリの x を圧縮したもの。区間は両端を含む）
la = [0] * (4 * m + 4)
lb = [INF] * (4 * m + 4)
has = [False] * (4 * m + 4)


def insert_line(node, l, r, a, b):
    while True:
        mid = (l + r) // 2
        xm = xs[mid]
        if not has[node]:
            has[node] = True
            la[node] = a
            lb[node] = b
            return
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


def insert_segment(node, l, r, ql, qr, a, b):
    # 圧縮した座標の範囲 [ql, qr]（両端を含む）に、直線を追加する
    if qr < l or r < ql:
        return
    if ql <= l and r <= qr:
        insert_line(node, l, r, a, b)
        return
    mid = (l + r) // 2
    insert_segment(2 * node, l, mid, ql, qr, a, b)
    insert_segment(2 * node + 1, mid + 1, r, ql, qr, a, b)


def add_segment(l, r, a, b):
    lo = bisect_left(xs, l)
    hi = bisect_left(xs, r) - 1
    if lo <= hi:
        insert_segment(1, 0, m - 1, lo, hi, a, b)


def get(x):
    idx = bisect_left(xs, x)
    node = 1
    l = 0
    r = m - 1
    best = INF
    while True:
        if has[node]:
            v = la[node] * x + lb[node]
            if v < best:
                best = v
        if l == r:
            break
        mid = (l + r) // 2
        if idx <= mid:
            node = 2 * node
            r = mid
        else:
            node = 2 * node + 1
            l = mid + 1
    return best


if m > 0:
    for l, r, a, b in segments:
        add_segment(l, r, a, b)
out = []
for t, x, r, a, b in queries:
    if t == 0:
        if m > 0:
            add_segment(x, r, a, b)
    else:
        v = get(x)
        out.append("INFINITY" if v >= INF else str(v))
print("\n".join(out))
