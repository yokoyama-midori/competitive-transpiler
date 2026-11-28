# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/enumerate_cliques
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

# 辺を、(次数, 頂点番号) の小さいほうから大きいほうへ向ける。クリークは、向きの順に並べて、1 回ずつ数える
out_adj = [set() for _ in range(n)]
for u, v in edges:
    if (deg[u], u) < (deg[v], v):
        out_adj[u].add(v)
    else:
        out_adj[v].add(u)

total = 0
for s in range(n):
    # 頂点 s を最初の頂点とするクリーク。候補は、s から出る辺の先
    stack = [(s, x[s], list(out_adj[s]))]
    while stack:
        v, prod, cands = stack.pop()
        total += prod
        for w in cands:
            # 次の頂点 w へ進む。残りの候補は、w から出る辺の先に限る（向きの順が、クリークの並びを 1 通りに決める）
            next_cands = [u for u in cands if u in out_adj[w]]
            stack.append((w, prod * x[w] % MOD, next_cands))
print(total % MOD)
