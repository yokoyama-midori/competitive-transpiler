# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/minimum_steiner_tree
import sys

input = sys.stdin.readline


import heapq

n, m = map(int, input().split())
adj = [[] for _ in range(n)]
weights = []
for i in range(m):
    u, v, wt = map(int, input().split())
    adj[u].append((v, wt, i))
    adj[v].append((u, wt, i))
    weights.append(wt)
k = int(input())
terminals = list(map(int, input().split())) if k > 0 else []

INF = 4 * 10**18
size = 1 << k
dp = [[INF] * n for _ in range(size)]
# 復元用。kind: 0 なら部分集合の分割（arg が一方の部分集合）、1 なら辺 arg からの伸長（from_vertex が元の頂点）
kind = [[-1] * n for _ in range(size)]
arg = [[-1] * n for _ in range(size)]
from_vertex = [[-1] * n for _ in range(size)]
for i, t in enumerate(terminals):
    dp[1 << i][t] = 0
for mask in range(1, size):
    row = dp[mask]
    sub = (mask - 1) & mask
    while sub > 0:
        other = mask ^ sub
        if sub < other:
            sub = (sub - 1) & mask
            continue
        a = dp[sub]
        b = dp[other]
        for v in range(n):
            c = a[v] + b[v]
            if c < row[v]:
                row[v] = c
                kind[mask][v] = 0
                arg[mask][v] = sub
        sub = (sub - 1) & mask
    heap = [(row[v], v) for v in range(n) if row[v] < INF]
    heapq.heapify(heap)
    while heap:
        d, v = heapq.heappop(heap)
        if d > row[v]:
            continue
        for to, wt, e in adj[v]:
            nd = d + wt
            if nd < row[to]:
                row[to] = nd
                kind[mask][to] = 1
                arg[mask][to] = e
                from_vertex[mask][to] = v
                heapq.heappush(heap, (nd, to))

if k <= 1:
    print(0, 0)
    print()
else:
    full = size - 1
    best_v = 0
    for v in range(n):
        if dp[full][v] < dp[full][best_v]:
            best_v = v
    chosen = set()
    stack = [(full, best_v)]
    while stack:
        mask, v = stack.pop()
        kd = kind[mask][v]
        if kd == -1:
            continue
        if kd == 0:
            sub = arg[mask][v]
            stack.append((sub, v))
            stack.append((mask ^ sub, v))
        else:
            chosen.add(arg[mask][v])
            stack.append((mask, from_vertex[mask][v]))
    edges = sorted(chosen)
    print(sum(weights[e] for e in edges), len(edges))
    print(*edges)
