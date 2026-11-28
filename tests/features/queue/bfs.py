import queue
from queue import LifoQueue, PriorityQueue

graph = {0: [1, 2], 1: [3], 2: [3, 4], 3: [5], 4: [5], 5: []}


def bfs(start):
    dist = {start: 0}
    que = queue.Queue()
    que.put(start)
    while not que.empty():
        v = que.get()
        for to in graph[v]:
            if to not in dist:
                dist[to] = dist[v] + 1
                que.put(to)
        que.task_done()
    return dist


print(sorted(bfs(0).items()))
q = queue.Queue()
for i in range(5):
    q.put(i * i)
print(q.qsize(), q.empty())
out = []
while q.qsize() > 0:
    out.append(q.get_nowait())
print(out, q.empty())

stack = LifoQueue()
for c in "abc":
    stack.put(c)
res = ""
while not stack.empty():
    res += stack.get()
print(res)

pq = PriorityQueue()
for x in [5, 1, 4, 2, 3]:
    pq.put(x)
pq.put_nowait(0)
sorted_out = []
while not pq.empty():
    sorted_out.append(pq.get())
print(sorted_out)

pq2 = queue.PriorityQueue()
pq2.put((3, "c"))
pq2.put((1, "a"))
pq2.put((2, "b"))
print(pq2.get(), pq2.qsize(), pq2.get()[1])
