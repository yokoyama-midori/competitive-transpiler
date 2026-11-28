# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/lca
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
parent = [0] + list(map(int, input().split()))
depth = [0] * n
for i in range(1, n):
    depth[i] = depth[parent[i]] + 1

LOG = max(1, n.bit_length())
up = [parent]
for k in range(1, LOG):
    prev = up[-1]
    up.append([prev[prev[v]] for v in range(n)])

out = []
for _ in range(q):
    u, v = map(int, input().split())
    if depth[u] < depth[v]:
        u, v = v, u
    d = depth[u] - depth[v]
    for k in range(LOG):
        if (d >> k) & 1:
            u = up[k][u]
    if u != v:
        for k in range(LOG - 1, -1, -1):
            if up[k][u] != up[k][v]:
                u = up[k][u]
                v = up[k][v]
        u = parent[u]
    out.append(u)
print("\n".join(map(str, out)))
