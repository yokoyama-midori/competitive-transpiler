# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/two_edge_connected_components
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
adj = [[] for _ in range(n)]
for i in range(m):
    a, b = map(int, input().split())
    adj[a].append((b, i))
    adj[b].append((a, i))

# lowlink による橋の検出（反復版）
order = [-1] * n
low = [0] * n
is_bridge = [False] * m
counter = 0
for s in range(n):
    if order[s] != -1:
        continue
    order[s] = low[s] = counter
    counter += 1
    stack = [(s, -1, 0)]
    while stack:
        v, pe, i = stack.pop()
        if i < len(adj[v]):
            stack.append((v, pe, i + 1))
            w, e = adj[v][i]
            if e == pe:
                continue
            if order[w] == -1:
                order[w] = low[w] = counter
                counter += 1
                stack.append((w, e, 0))
            else:
                low[v] = min(low[v], order[w])
        elif stack:
            u = stack[-1][0]
            low[u] = min(low[u], low[v])
            if low[v] > order[u]:
                is_bridge[pe] = True

# 橋を使わずに到達できる頂点を、1 つの成分にする
comp = [-1] * n
comps = []
for s in range(n):
    if comp[s] != -1:
        continue
    comp[s] = len(comps)
    members = [s]
    stack = [s]
    while stack:
        v = stack.pop()
        for w, e in adj[v]:
            if not is_bridge[e] and comp[w] == -1:
                comp[w] = comp[s]
                members.append(w)
                stack.append(w)
    comps.append(members)
print(len(comps))
for c in comps:
    print(len(c), *c)
