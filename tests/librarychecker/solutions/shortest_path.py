# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/shortest_path
import heapq
import sys

input = sys.stdin.readline

n, m, s, t = map(int, input().split())
graph = [[] for _ in range(n)]
for _ in range(m):
    a, b, c = map(int, input().split())
    graph[a].append((b, c))

INF = float("inf")
dist = [INF] * n
prev = [-1] * n
dist[s] = 0
heap = [(0, s)]
while heap:
    d, v = heapq.heappop(heap)
    if d > dist[v]:
        continue
    for w, c in graph[v]:
        nd = d + c
        if nd < dist[w]:
            dist[w] = nd
            prev[w] = v
            heapq.heappush(heap, (nd, w))

if dist[t] == INF:
    print(-1)
else:
    path = [t]
    while path[-1] != s:
        path.append(prev[path[-1]])
    path.reverse()
    print(dist[t], len(path) - 1)
    for i in range(len(path) - 1):
        print(path[i], path[i + 1])
