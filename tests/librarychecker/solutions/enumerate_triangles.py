# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/enumerate_triangles
import sys

input = sys.stdin.readline

MOD = 998244353

n, m = map(int, input().split())
x = list(map(int, input().split()))
edges = []
deg = [0] * n
for _ in range(m):
    u, v = map(int, input().split())
    edges.append((u, v))
    deg[u] += 1
    deg[v] += 1

# 辺を、(次数, 頂点番号) の小さいほうから大きいほうへ向ける
out_adj = [[] for _ in range(n)]
for u, v in edges:
    if (deg[u], u) < (deg[v], v):
        out_adj[u].append(v)
    else:
        out_adj[v].append(u)

mark = [-1] * n
ans = 0
for u in range(n):
    for v in out_adj[u]:
        mark[v] = u
    for v in out_adj[u]:
        for w in out_adj[v]:
            if mark[w] == u:
                ans = (ans + x[u] * x[v] % MOD * x[w]) % MOD
print(ans)
