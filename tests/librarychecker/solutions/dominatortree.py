# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/dominatortree
import sys

input = sys.stdin.readline

n, m, s = map(int, input().split())
adj = [[] for _ in range(n)]
radj = [[] for _ in range(n)]
for _ in range(m):
    a, b = map(int, input().split())
    adj[a].append(b)
    radj[b].append(a)

# Lengauer-Tarjan 法。semi[v] は、半支配頂点の、深さ優先探索での番号
parent = [-1] * n
semi = [-1] * n
vertex = []
semi[s] = 0
vertex.append(s)
stack = [(s, 0)]
while stack:
    v, i = stack.pop()
    if i < len(adj[v]):
        stack.append((v, i + 1))
        w = adj[v][i]
        if semi[w] == -1:
            semi[w] = len(vertex)
            vertex.append(w)
            parent[w] = v
            stack.append((w, 0))

label = list(range(n))
ancestor = [-1] * n
dom = [-1] * n
bucket = [[] for _ in range(n)]


def evaluate(v):
    if ancestor[v] == -1:
        return v
    path = []
    x = v
    while ancestor[ancestor[x]] != -1:
        path.append(x)
        x = ancestor[x]
    for y in reversed(path):
        a = ancestor[y]
        if semi[label[a]] < semi[label[y]]:
            label[y] = label[a]
        ancestor[y] = ancestor[a]
    return label[v]


cnt = len(vertex)
for i in range(cnt - 1, 0, -1):
    w = vertex[i]
    for v in radj[w]:
        if semi[v] == -1:
            continue
        u = evaluate(v)
        if semi[u] < semi[w]:
            semi[w] = semi[u]
    bucket[vertex[semi[w]]].append(w)
    p = parent[w]
    ancestor[w] = p
    for v in bucket[p]:
        u = evaluate(v)
        dom[v] = u if semi[u] < semi[v] else p
    bucket[p] = []
for i in range(1, cnt):
    w = vertex[i]
    if dom[w] != vertex[semi[w]]:
        dom[w] = dom[dom[w]]

dom[s] = s
print(*dom)
