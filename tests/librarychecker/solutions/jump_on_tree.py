# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/jump_on_tree
import sys
from collections import deque

input = sys.stdin.readline

n, q = map(int, input().split())
adj = [[] for _ in range(n)]
for _ in range(n - 1):
    a, b = map(int, input().split())
    adj[a].append(b)
    adj[b].append(a)

parent = [0] * n
depth = [-1] * n
depth[0] = 0
queue = deque([0])
while queue:
    v = queue.popleft()
    for w in adj[v]:
        if depth[w] == -1:
            depth[w] = depth[v] + 1
            parent[w] = v
            queue.append(w)

LOG = max(1, n.bit_length())
up = [parent]
for k in range(1, LOG):
    prev = up[-1]
    up.append([prev[prev[v]] for v in range(n)])


def ancestor(v, d):
    # v の d 個上の祖先
    for k in range(LOG):
        if (d >> k) & 1:
            v = up[k][v]
    return v


def lca(u, v):
    if depth[u] < depth[v]:
        u, v = v, u
    u = ancestor(u, depth[u] - depth[v])
    if u == v:
        return u
    for k in range(LOG - 1, -1, -1):
        if up[k][u] != up[k][v]:
            u = up[k][u]
            v = up[k][v]
    return parent[u]


out = []
for _ in range(q):
    s, t, i = map(int, input().split())
    c = lca(s, t)
    up_len = depth[s] - depth[c]
    total = up_len + depth[t] - depth[c]
    if i > total:
        out.append(-1)
    elif i <= up_len:
        out.append(ancestor(s, i))
    else:
        out.append(ancestor(t, total - i))
print("\n".join(map(str, out)))
