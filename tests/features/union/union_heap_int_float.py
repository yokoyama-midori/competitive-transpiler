# int と float が混在する値（float("inf") で初期化した距離に、整数を代入する）を、heapq に入れる
import heapq

INF = float("inf")
graph = {0: [(1, 4), (2, 1)], 1: [(3, 1)], 2: [(1, 2), (3, 5)], 3: [], 4: []}
dist = [INF] * 5
dist[0] = 0
heap = [(dist[0], 0)]
while heap:
    d, v = heapq.heappop(heap)
    if d > dist[v]:
        continue
    for w, c in graph[v]:
        nd = d + c
        if nd < dist[w]:
            dist[w] = nd
            heapq.heappush(heap, (dist[w], w))
print(dist)
print(dist[3], dist[4])

values = [INF, 3, 2.5, 7, 0.5]
values.append(1)
heapq.heapify(values)
out = []
while values:
    out.append(heapq.heappop(values))
print(out)
