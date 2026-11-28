# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/range_add_range_min
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))

# 区間加算・区間最小の遅延セグメント木（遅延を子へ伝えない形）
low = [0] * (4 * n)
lazy = [0] * (4 * n)


def build(node, l, r):
    if r - l == 1:
        low[node] = a[l]
        return
    mid = (l + r) // 2
    build(2 * node, l, mid)
    build(2 * node + 1, mid, r)
    low[node] = min(low[2 * node], low[2 * node + 1])


def update(node, l, r, ql, qr, x):
    if qr <= l or r <= ql:
        return
    if ql <= l and r <= qr:
        low[node] += x
        lazy[node] += x
        return
    mid = (l + r) // 2
    update(2 * node, l, mid, ql, qr, x)
    update(2 * node + 1, mid, r, ql, qr, x)
    low[node] = min(low[2 * node], low[2 * node + 1]) + lazy[node]


def query(node, l, r, ql, qr):
    if qr <= l or r <= ql:
        return 4 * 10**18
    if ql <= l and r <= qr:
        return low[node]
    mid = (l + r) // 2
    return min(query(2 * node, l, mid, ql, qr), query(2 * node + 1, mid, r, ql, qr)) + lazy[node]


build(1, 0, n)
out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        update(1, 0, n, int(t[1]), int(t[2]), int(t[3]))
    else:
        out.append(query(1, 0, n, int(t[1]), int(t[2])))
print("\n".join(map(str, out)))
