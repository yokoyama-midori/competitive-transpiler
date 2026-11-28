import sys
from heapq import heappush, heappop

input = sys.stdin.readline
n, m = map(int, input().split())
g = [[] for _ in range(n)]
for _ in range(m):
    a, b, c = map(int, input().split())
    g[a].append((b, c))
    g[b].append((a, c))
INF = 10**18
dist = [INF] * n
dist[0] = 0
pq = [(0, 0)]
while pq:
    d, v = heappop(pq)
    if d > dist[v]:
        continue
    for to, c in g[v]:
        nd = d + c
        if nd < dist[to]:
            dist[to] = nd
            heappush(pq, (nd, to))
print(*dist)
