# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/bipartite_edge_coloring
import sys

input = sys.stdin.readline

import sys

input = sys.stdin.readline
L, R, M = map(int, input().split())
n = L + R
eu = [0] * M
ev = [0] * M
deg = [0] * n
for i in range(M):
    a, b = map(int, input().split())
    eu[i] = a
    ev[i] = L + b
    deg[a] += 1
    deg[L + b] += 1
K = max(deg)

# at[v][c] = 色 c の辺の番号（v に接する辺で、色 c のもの）
at = [dict() for _ in range(n)]
color = [-1] * M
ptr = [0] * n  # 頂点 v で、これより小さい色は、すべて使われている


def free_color(v):
    d = at[v]
    c = ptr[v]
    while c in d:
        c += 1
    ptr[v] = c
    return c


for i in range(M):
    u = eu[i]
    v = ev[i]
    c1 = free_color(u)
    c2 = free_color(v)
    if c1 not in at[v]:
        c2 = c1
    elif c2 not in at[u]:
        c1 = c2
    else:
        # v から、色 c1 と c2 が交互に並ぶ道をたどり、2 色を入れ替える。道は u に届かない
        path = []
        x = v
        c = c1
        while c in at[x]:
            e = at[x][c]
            path.append(e)
            x = eu[e] + ev[e] - x
            c = c1 + c2 - c
        for e in path:
            del at[eu[e]][color[e]]
            del at[ev[e]][color[e]]
        for e in path:
            color[e] = c1 + c2 - color[e]
            at[eu[e]][color[e]] = e
            at[ev[e]][color[e]] = e
        for e in path:
            for w in (eu[e], ev[e]):
                if ptr[w] > min(c1, c2):
                    ptr[w] = min(c1, c2)
        c2 = c1
    color[i] = c1
    at[u][c1] = i
    at[v][c1] = i
print(K)
print("\n".join(map(str, color)))
