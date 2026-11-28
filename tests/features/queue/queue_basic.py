import queue
from queue import LifoQueue, PriorityQueue as PQ


def bfs(adj, s):
    dist = {s: 0}
    que = queue.Queue()
    que.put(s)
    while not que.empty():
        v = que.get()
        for w in adj[v]:
            if w not in dist:
                dist[w] = dist[v] + 1
                que.put(w)
    return dist


adj = {1: [2, 3], 2: [4], 3: [4], 4: []}
print(bfs(adj, 1))
q = queue.Queue()
for x in (5, 6, 7):
    q.put(x)
print(q.qsize(), q.get(), q.get_nowait(), q.qsize(), q.empty(), q.get(), q.empty())

st = LifoQueue()
for x in "abc":
    st.put(x)
out = []
while not st.empty():
    out.append(st.get())
print(out, st.qsize())

pq = PQ()
for item in [(3, "c"), (1, "a"), (2, "b"), (1, "z")]:
    pq.put(item)
print(pq.qsize(), [pq.get() for _ in range(4)], pq.empty())

bounded = queue.Queue(maxsize=2)
bounded.put(1)
bounded.put(2)
print(bounded.full(), bounded.qsize())
bounded.task_done()
