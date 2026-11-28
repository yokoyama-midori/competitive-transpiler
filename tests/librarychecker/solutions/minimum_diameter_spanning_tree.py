# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/minimum_diameter_spanning_tree
import sys

input = sys.stdin.readline

import heapq

n, m = map(int, input().split())
best_edge = {}  # (小さい頂点, 大きい頂点) -> (重み, 辺の番号)
for i in range(m):
    a, b, c = map(int, input().split())
    if a == b:
        continue
    key = (a, b) if a < b else (b, a)
    if key not in best_edge or c < best_edge[key][0]:
        best_edge[key] = (c, i)

adj = [[] for _ in range(n)]
for (a, b), (c, i) in best_edge.items():
    adj[a].append((b, c, i))
    adj[b].append((a, c, i))

if n == 1:
    print(0)
    print()
else:
    INF = 10**18
    dist = []
    pred_vertex = []
    pred_edge = []
    for s in range(n):
        d = [INF] * n
        pv = [-1] * n
        pe = [-1] * n
        d[s] = 0
        heap = [(0, s)]
        while heap:
            x, v = heapq.heappop(heap)
            if x > d[v]:
                continue
            for w, c, i in adj[v]:
                nd = x + c
                if nd < d[w]:
                    d[w] = nd
                    pv[w] = v
                    pe[w] = i
                    heapq.heappush(heap, (nd, w))
        dist.append(d)
        pred_vertex.append(pv)
        pred_edge.append(pe)

    # 辺 (u, v, w) の上の位置 x（座標は、2 倍にして X = 2x）に中心を置いたときの、最も遠い頂点までの距離の 2 倍 f2 を、最小にする
    NEG = -(10**15)
    best = None
    for (u, v), (w, idx) in best_edge.items():
        a = dist[u]
        b = dist[v]
        order = sorted(range(n), key=lambda k: b[k] + w - a[k])
        t2 = [b[k] + w - a[k] for k in order]
        pre = [NEG] * (n + 1)
        for i in range(n):
            pre[i + 1] = max(pre[i], b[order[i]])
        suf = [NEG] * (n + 1)
        for i in range(n - 1, -1, -1):
            suf[i] = max(suf[i + 1], a[order[i]])
        for i in range(n + 1):
            lo = t2[i - 1] if i > 0 else 0
            hi = t2[i] if i < n else 2 * w
            if lo < 0:
                lo = 0
            if hi > 2 * w:
                hi = 2 * w
            if lo > hi:
                continue
            pre_b = pre[i]
            suf_a = suf[i]
            x = pre_b + w - suf_a
            if x < lo:
                x = lo
            if x > hi:
                x = hi
            f2 = max(2 * suf_a + x, 2 * pre_b + 2 * w - x)
            if best is None or f2 < best[0]:
                best = (f2, u, v, w, idx, x)

    f2, u, v, w, idx, x = best
    # t2 が x 以上の頂点は u 側（u からの最短路木）、そうでなければ v 側（v からの最短路木）
    edges = []
    count_u = 0
    count_v = 0
    for k in range(n):
        if dist[v][k] + w - dist[u][k] >= x:
            count_u += 1
            if k != u:
                edges.append(pred_edge[u][k])
        else:
            count_v += 1
            if k != v:
                edges.append(pred_edge[v][k])
    if count_u > 0 and count_v > 0:
        edges.append(idx)
    # できた木の直径を求める（重みつきの木で、2 回の探索）
    tree = [[] for _ in range(n)]
    edge_info = {}
    for (a2, b2), (c2, i2) in best_edge.items():
        edge_info[i2] = (a2, b2, c2)
    for e in edges:
        a2, b2, c2 = edge_info[e]
        tree[a2].append((b2, c2))
        tree[b2].append((a2, c2))

    def farthest(src):
        d = [-1] * n
        d[src] = 0
        stack = [src]
        while stack:
            p = stack.pop()
            for q, c in tree[p]:
                if d[q] < 0:
                    d[q] = d[p] + c
                    stack.append(q)
        far = src
        for k in range(n):
            if d[k] > d[far]:
                far = k
        return far, d[far]

    s1, _ = farthest(0)
    _, diameter = farthest(s1)
    print(diameter)
    print(*edges)
