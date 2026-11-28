# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/connected_components_of_complement_graph
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
adj = [set() for _ in range(n)]
for _ in range(m):
    a, b = map(int, input().split())
    adj[a].add(b)
    adj[b].add(a)

# 補グラフの幅優先探索。まだ訪れていない頂点のリストから、元のグラフで隣り合わない頂点だけを取り出す
unvisited = list(range(n))
comps = []
while unvisited:
    start = unvisited.pop()
    comp = [start]
    queue = [start]
    while queue:
        v = queue.pop()
        rest = []
        for w in unvisited:
            if w in adj[v]:
                rest.append(w)
            else:
                comp.append(w)
                queue.append(w)
        unvisited = rest
    comps.append(comp)
print(len(comps))
for c in comps:
    print(len(c), *c)
