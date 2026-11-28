# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/manhattanmst
import sys
from bisect import bisect_left

input = sys.stdin.readline

n = int(input())
px = []
py = []
for _ in range(n):
    x, y = map(int, input().split())
    px.append(x)
    py.append(y)

edges = []


def add_edges(xs, ys):
    # 各点 i に対し、x が i 以上、y - x が i 以上の範囲（45 度から 90 度の扇形）で、x + y が最小の点 j への辺を作る
    order = sorted(range(n), key=lambda i: (-xs[i], -ys[i]))
    keys = sorted(set(ys[i] - xs[i] for i in range(n)))
    k = len(keys)
    # 添字を逆順にして、接尾辞の最小を、通常の Fenwick 木（接頭辞）で求める
    inf = 4 * 10**18
    best_val = [inf] * (k + 1)
    best_idx = [-1] * (k + 1)
    for i in order:
        key = ys[i] - xs[i]
        pos = k - bisect_left(keys, key)  # 大きい key ほど、小さい位置
        # 位置 1..pos（key 以上）の最小
        j = pos
        bv = inf
        bi = -1
        while j > 0:
            if best_val[j] < bv:
                bv = best_val[j]
                bi = best_idx[j]
            j -= j & -j
        if bi != -1:
            edges.append((bv - (xs[i] + ys[i]), i, bi))
        value = xs[i] + ys[i]
        j = pos
        while j <= k:
            if value < best_val[j]:
                best_val[j] = value
                best_idx[j] = i
            j += j & -j


add_edges(px, py)
add_edges(py, px)
add_edges([-x for x in px], py)
add_edges(py, [-x for x in px])
edges.sort()

parent = list(range(n))


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


total = 0
chosen = []
for d, u, v in edges:
    ru = find(u)
    rv = find(v)
    if ru != rv:
        parent[ru] = rv
        total += abs(px[u] - px[v]) + abs(py[u] - py[v])
        chosen.append((u, v))
print(total)
for u, v in chosen:
    print(u, v)
