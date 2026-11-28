# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/tree_decomposition_width_2
import sys

input = sys.stdin.readline

import sys

input = sys.stdin.readline
_, _, ns, ms = input().split()
n = int(ns)
m = int(ms)
adj = [set() for _ in range(n)]
for _ in range(m):
    line = input().split()
    while line[0] == "c":  # コメント行
        line = input().split()
    a = int(line[0]) - 1
    b = int(line[1]) - 1
    adj[a].add(b)
    adj[b].add(a)

removed = [False] * n
stack = [v for v in range(n) if len(adj[v]) <= 2]
order = []  # 取り除いた順
bag_nbrs = [None] * n  # 取り除いたときの隣接頂点
while stack:
    v = stack.pop()
    if removed[v] or len(adj[v]) > 2:
        continue
    nb = list(adj[v])
    removed[v] = True
    bag_nbrs[v] = nb
    order.append(v)
    for u in nb:
        adj[u].discard(v)
    if len(nb) == 2:
        a = nb[0]
        b = nb[1]
        adj[a].add(b)
        adj[b].add(a)
    for u in nb:
        if len(adj[u]) <= 2:
            stack.append(u)
    adj[v] = set()

if len(order) < n:
    print(-1)
    sys.exit()

pos = [0] * n
for i in range(n):
    pos[order[i]] = i
# 頂点 v の袋は、v とその隣接頂点。親は、隣接頂点のうち、最も早く取り除かれたものの袋
lines = ["s td " + str(n) + " 2 " + str(n)]
for v in range(n):
    lines.append("b " + str(v + 1) + " " + str(v + 1) + "".join(" " + str(u + 1) for u in bag_nbrs[v]))
tree = []
roots = []
for v in range(n):
    nb = bag_nbrs[v]
    if not nb:
        roots.append(v)
    else:
        p = nb[0]
        for u in nb:
            if pos[u] < pos[p]:
                p = u
        tree.append((v + 1, p + 1))
for i in range(len(roots) - 1):
    tree.append((roots[i] + 1, roots[i + 1] + 1))
for a, b in tree:
    lines.append(str(a) + " " + str(b))
print("\n".join(lines))
