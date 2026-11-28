# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/cycle_detection_undirected
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
adj = [[] for _ in range(n)]
for i in range(m):
    u, v = map(int, input().split())
    adj[u].append((v, i))
    if u != v:
        adj[v].append((u, i))
    # 自己ループは、頂点 u の隣接リストに 1 回だけ入れる

# 0: 未訪問、1: 探索中（スタックにある）、2: 完了
state = [0] * n
parent = [-1] * n
parent_edge = [-1] * n
cycle_vertices = []
cycle_edges = []
for s in range(n):
    if state[s] != 0 or cycle_vertices:
        continue
    state[s] = 1
    stack = [(s, 0)]
    while stack and not cycle_vertices:
        v, i = stack.pop()
        if i < len(adj[v]):
            stack.append((v, i + 1))
            w, e = adj[v][i]
            if e == parent_edge[v]:
                continue
            if state[w] == 0:
                state[w] = 1
                parent[w] = v
                parent_edge[w] = e
                stack.append((w, 0))
            elif state[w] == 1:
                # 祖先 w への辺が見つかった。w から v までの経路と、この辺が閉路になる
                x = v
                vs = [v]
                es = [e]
                while x != w:
                    es.append(parent_edge[x])
                    x = parent[x]
                    vs.append(x)
                vs.reverse()
                es.reverse()
                # vs: w, ..., v。es: w と次の頂点を結ぶ辺 ... v と w を結ぶ辺（e）
                cycle_vertices = vs
                cycle_edges = es
        else:
            state[v] = 2

if cycle_vertices:
    print(len(cycle_vertices))
    print(*cycle_vertices)
    print(*cycle_edges)
else:
    print(-1)
