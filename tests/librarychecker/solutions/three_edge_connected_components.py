# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/three_edge_connected_components
import sys

input = sys.stdin.readline

import random
import sys

input = sys.stdin.readline
n, m = map(int, input().split())
adj = [[] for _ in range(n)]  # (隣の頂点, 辺の番号)
ea = [0] * m
eb = [0] * m
for i in range(m):
    a, b = map(int, input().split())
    ea[i] = a
    eb[i] = b
    if a != b:
        adj[a].append((b, i))
        adj[b].append((a, i))

P = (1 << 61) - 1

# 深さ優先探索で、探索木を作る（木でない辺は、先祖と子孫を結ぶ後退辺になる）
parent = [-1] * n
depth = [0] * n
root = [-1] * n
visited = [False] * n
is_tree = [False] * m
order = []  # 親が子より先に並ぶ
for s in range(n):
    if visited[s]:
        continue
    visited[s] = True
    root[s] = s
    order.append(s)
    stack = [s]
    it = {s: 0}
    while stack:
        v = stack[-1]
        i = it[v]
        if i < len(adj[v]):
            it[v] = i + 1
            w, e = adj[v][i]
            if not visited[w]:
                visited[w] = True
                parent[w] = v
                depth[w] = depth[v] + 1
                root[w] = s
                is_tree[e] = True
                order.append(w)
                it[w] = 0
                stack.append(w)
        else:
            stack.pop()

# 木でない辺に、乱数を割り当てる。木の辺は、それを覆う木でない辺の乱数の排他的論理和をもつ
acc = [0] * n
nontree_values = set()
for i in range(m):
    if ea[i] != eb[i] and not is_tree[i]:
        r = random.randint(1, (1 << 40) - 1)
        acc[ea[i]] ^= r
        acc[eb[i]] ^= r
        nontree_values.add(r)
for v in reversed(order):
    p = parent[v]
    if p >= 0:
        acc[p] ^= acc[v]
# acc[v] は、v から親への木の辺のハッシュ値（0 なら橋）。同じ値の辺は、2 本で切れる組をつくる

classes = {}
for v in range(n):
    if parent[v] >= 0 and acc[v] != 0:
        classes.setdefault(acc[v], []).append(v)

# delta[v]: 辺 (v, 親) をまたぐと、署名に加わる値
delta = [0] * n
for v in range(n):
    if parent[v] >= 0 and acc[v] == 0:
        delta[v] = random.randint(1, (1 << 50) - 1)  # 橋は、1 本で分ける
for h, members in classes.items():
    k = len(members)
    with_edge = h in nontree_values  # 木でない辺 1 本が、同じ類に入る
    if k == 1 and not with_edge:
        continue
    members.sort(key=lambda v: depth[v])
    for r in range(k):
        if with_edge:
            gain = 1
        else:
            # 根の側の弧と、最も深い辺より下の弧は、つながっている（番号を k で割った余り）
            gain = 1 if r + 1 < k else 1 - k
        delta[members[r]] = h * gain % P

sig = [0] * n
for v in order:
    p = parent[v]
    if p >= 0:
        sig[v] = (sig[p] + delta[v]) % P

groups = {}
for v in range(n):
    groups.setdefault((root[v], sig[v]), []).append(v)
out = [str(len(groups))]
for g in groups.values():
    out.append(str(len(g)) + " " + " ".join(map(str, g)))
print("\n".join(out))
