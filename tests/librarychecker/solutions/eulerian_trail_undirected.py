# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/eulerian_trail_undirected
import sys

input = sys.stdin.readline

t = int(input())
out = []
for _ in range(t):
    n, m = map(int, input().split())
    adj = [[] for _ in range(n)]
    deg = [0] * n
    for i in range(m):
        u, v = map(int, input().split())
        adj[u].append((v, i))
        adj[v].append((u, i))
        deg[u] += 1
        deg[v] += 1
    odd = [v for v in range(n) if deg[v] % 2 == 1]
    if len(odd) not in (0, 2):
        out.append("No")
        continue
    start = odd[0] if odd else 0
    if not odd:
        for v in range(n):
            if deg[v] > 0:
                start = v
                break
    # Hierholzer 法
    used = [False] * m
    ptr = [0] * n
    stack = [(start, -1)]
    vs = []
    es = []
    while stack:
        v, e = stack[-1]
        while ptr[v] < len(adj[v]) and used[adj[v][ptr[v]][1]]:
            ptr[v] += 1
        if ptr[v] < len(adj[v]):
            w, i = adj[v][ptr[v]]
            used[i] = True
            stack.append((w, i))
        else:
            stack.pop()
            vs.append(v)
            es.append(e)
    if len(vs) != m + 1:
        out.append("No")
        continue
    vs.reverse()
    es.reverse()
    out.append("Yes")
    out.append(" ".join(map(str, vs)))
    out.append(" ".join(map(str, es[1:])))
print("\n".join(out))
