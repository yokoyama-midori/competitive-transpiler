# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/vertex_add_path_sum
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))
adj = [[] for _ in range(n)]
for _ in range(n - 1):
    u, v = map(int, input().split())
    adj[u].append(v)
    adj[v].append(u)

# 根 0 から探索する。行きがけ順の番号 tin と、部分木の終わり tout を求める
parent = [0] * n
depth = [0] * n
tin = [0] * n
tout = [0] * n
base = a[:]  # 根からその頂点までの、初期値の和
stack = [0]
it = [0] * n
tin[0] = 0
order = 1
while stack:
    v = stack[-1]
    if it[v] < len(adj[v]):
        w = adj[v][it[v]]
        it[v] += 1
        if w != parent[v]:
            parent[w] = v
            depth[w] = depth[v] + 1
            base[w] += base[v]
            tin[w] = order
            order += 1
            stack.append(w)
    else:
        tout[v] = order
        stack.pop()

LOG = max(1, n.bit_length())
up = [parent]
for k in range(1, LOG):
    prev = up[-1]
    up.append([prev[prev[v]] for v in range(n)])


def lca(u, v):
    if depth[u] < depth[v]:
        u, v = v, u
    d = depth[u] - depth[v]
    for k in range(LOG):
        if (d >> k) & 1:
            u = up[k][u]
    if u == v:
        return u
    for k in range(LOG - 1, -1, -1):
        if up[k][u] != up[k][v]:
            u = up[k][u]
            v = up[k][v]
    return parent[u]


# 区間加算・一点取得の Fenwick 木
tree = [0] * (n + 2)


def range_add(l, r, x):
    i = l + 1
    while i <= n:
        tree[i] += x
        i += i & -i
    i = r + 1
    while i <= n:
        tree[i] -= x
        i += i & -i


def point_get(p):
    i = p + 1
    s = 0
    while i > 0:
        s += tree[i]
        i -= i & -i
    return s


def root_sum(v):
    return base[v] + point_get(tin[v])


out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        p = int(t[1])
        x = int(t[2])
        a[p] += x
        range_add(tin[p], tout[p], x)
    else:
        u = int(t[1])
        v = int(t[2])
        c = lca(u, v)
        out.append(root_sum(u) + root_sum(v) - 2 * root_sum(c) + a[c])
print("\n".join(map(str, out)))
