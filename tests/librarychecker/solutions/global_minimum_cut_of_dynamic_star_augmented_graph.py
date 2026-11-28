# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/global_minimum_cut_of_dynamic_star_augmented_graph
import heapq
import sys

sys.setrecursionlimit(100000)
INF = 1 << 60

# 方針（Iwata らの extreme vertex set）: 頂点を、最大隣接順序に似た並びにして、最後の 2 頂点を併合することを繰り返すと、
# 全体の最小カットになりうる頂点集合（extreme vertex set）が、木（laminar 族）の形で得られる。
# 各集合 S について、G での辺の重み b[S] と、S の頂点の a の和を足した値の、最小値が、答えになる。
# a の更新は、その頂点から木の根までの、全ての集合への加算になるので、HL 分解と、遅延つきセグメント木で処理する。

data = sys.stdin.buffer.read().split()
n = int(data[0])
m = int(data[1])
q = int(data[2])
a = [int(data[3 + i]) for i in range(n)]
pos = 3 + n
graph = [[] for _ in range(n)]
for i in range(m):
    u = int(data[pos])
    v = int(data[pos + 1])
    w = int(data[pos + 2])
    pos += 3
    if w == 0:
        continue
    graph[u].append((v, w))
    graph[v].append((u, w))

# 最大隣接順序に似た順序で、最後の 2 頂点を併合する
tree = [[] for _ in range(2 * n - 1)]
g = [list(row) for row in graph]
used = [True] * (2 * n - 1)
for step in range(n - 1):
    g.append([])
    total = n + step
    order = []
    visited = [False] * total
    cost = [0] * total
    heap = []
    for j in range(total):
        if used[j]:
            s = 0
            for (u, w) in g[j]:
                s += w
            cost[j] = s
            heapq.heappush(heap, (s, j))
    for j in range(n - step):
        while True:
            c, v = heapq.heappop(heap)
            if visited[v]:
                continue
            visited[v] = True
            order.append(v)
            for (u, w) in g[v]:
                if not visited[u]:
                    cost[u] -= w
                    heapq.heappush(heap, (cost[u], u))
            break
    v0 = order[n - step - 1]
    v1 = order[n - step - 2]
    g[v0] = []
    g[v1] = []
    used[v0] = False
    used[v1] = False
    new_node = n + step
    for j in range(total):
        if used[j]:
            row = g[j]
            for t in range(len(row)):
                u, w = row[t]
                if u == v0 or u == v1:
                    row[t] = (new_node, w)
                    g[new_node].append((j, w))
    tree[new_node].append(v0)
    tree[new_node].append(v1)

# HL 分解
total_nodes = 2 * n - 1
root = total_nodes - 1
parent = [-1] * total_nodes
depth = [0] * total_nodes
heavy = [-1] * total_nodes
size = [1] * total_nodes
order_nodes = [root]
for v in order_nodes:
    for u in tree[v]:
        parent[u] = v
        depth[u] = depth[v] + 1
        order_nodes.append(u)
for v in reversed(order_nodes):
    best = 0
    for u in tree[v]:
        size[v] += size[u]
        if size[u] > best:
            best = size[u]
            heavy[v] = u
vid = [-1] * total_nodes
head = [0] * total_nodes
counter = 0
queue = [root]
qi = 0
while qi < len(queue):
    v = queue[qi]
    qi += 1
    u = v
    while u != -1:
        vid[u] = counter
        counter += 1
        head[u] = v
        for w in tree[u]:
            if w != heavy[u]:
                queue.append(w)
        u = heavy[u]

# 遅延つきセグメント木（区間加算、全体の最小値）
leaves = 1
while leaves < total_nodes:
    leaves *= 2
mn = [INF] * (2 * leaves)
lazy = [0] * (2 * leaves)


def seg_add(node, lo, hi, l, r, x):
    if r <= lo or hi <= l:
        return
    if l <= lo and hi <= r:
        mn[node] += x
        lazy[node] += x
        return
    mid = (lo + hi) // 2
    seg_add(2 * node, lo, mid, l, r, x)
    seg_add(2 * node + 1, mid, hi, l, r, x)
    left = mn[2 * node]
    right = mn[2 * node + 1]
    mn[node] = (left if left < right else right) + lazy[node]


def query(v, x):
    while v >= 0:
        seg_add(1, 0, leaves, vid[head[v]], vid[v] + 1, x)
        v = parent[head[v]]
    return mn[1]


# 各集合 S の、G での辺の重み b[S]。辺 (u, v) は、u と v から、共通の祖先の手前までの、全ての集合に、重みを加える
b = [0] * total_nodes
for i in range(n):
    for (j, w) in graph[i]:
        if i > j:
            continue
        u = i
        v = j
        while u != v:
            if depth[u] < depth[v]:
                u, v = v, u
            b[u] += w
            u = parent[u]
for i in range(total_nodes):
    seg_add(1, 0, leaves, vid[i], vid[i] + 1, b[i] - INF)
for i in range(n):
    query(i, a[i])
out = []
for _ in range(q):
    v = int(data[pos])
    w = int(data[pos + 1])
    pos += 2
    out.append(query(v, w - a[v]))
    a[v] = w
print("\n".join(map(str, out)))
