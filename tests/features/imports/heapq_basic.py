import heapq
from heapq import heappush, heappop

h = []
for x in [5, 3, 8, 1, 9, 2, 7]:
    heappush(h, x)
print(h)
print(h[0], len(h))
out = []
while h:
    out.append(heappop(h))
print(out)

a = [9, 4, 7, 1, 8, 2, 6, 3]
heapq.heapify(a)
print(a)
print(heapq.heappushpop(a, 0), heapq.heappushpop(a, 5), a)
print(heapq.heapreplace(a, 10), a)

pq = [(3, "c"), (1, "a")]
heapq.heapify(pq)
heappush(pq, (2, "b"))
heappush(pq, (1, "0"))
while pq:
    d, name = heappop(pq)
    print(d, name)

fl = [3.5, 1.25]
heapq.heapify(fl)
heappush(fl, 0.5)
print(heappop(fl), fl)
push = heapq.heappush
push(fl, 2.0)
print(fl)
