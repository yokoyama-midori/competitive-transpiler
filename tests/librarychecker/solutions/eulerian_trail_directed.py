# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/eulerian_trail_directed
import sys

input = sys.stdin.readline

t = int(input())
out = []
for _ in range(t):
    n, m = map(int, input().split())
    adj = [[] for _ in range(n)]
    diff = [0] * n  # 出次数 - 入次数
    for i in range(m):
        u, v = map(int, input().split())
        adj[u].append((v, i))
        diff[u] += 1
        diff[v] -= 1
    starts = [v for v in range(n) if diff[v] == 1]
    ends = [v for v in range(n) if diff[v] == -1]
    bad = any(d < -1 or d > 1 for d in diff) or len(starts) > 1 or len(ends) > 1
    if bad or len(starts) != len(ends):
        out.append("No")
        continue
    start = starts[0] if starts else 0
    if not starts:
        for v in range(n):
            if adj[v]:
                start = v
                break
    ptr = [0] * n
    stack = [(start, -1)]
    vs = []
    es = []
    while stack:
        v, e = stack[-1]
        if ptr[v] < len(adj[v]):
            w, i = adj[v][ptr[v]]
            ptr[v] += 1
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
