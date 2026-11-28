# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/double_ended_priority_queue
import heapq
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
initial = list(map(int, input().split()))

values = []
alive = []
min_heap = []
max_heap = []


def push(x):
    i = len(values)
    values.append(x)
    alive.append(True)
    heapq.heappush(min_heap, (x, i))
    heapq.heappush(max_heap, (-x, i))


for x in initial:
    push(x)

out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        push(int(t[1]))
    elif t[0] == "1":
        while not alive[min_heap[0][1]]:
            heapq.heappop(min_heap)
        x, i = heapq.heappop(min_heap)
        alive[i] = False
        out.append(x)
    else:
        while not alive[max_heap[0][1]]:
            heapq.heappop(max_heap)
        x, i = heapq.heappop(max_heap)
        alive[i] = False
        out.append(-x)
print("\n".join(map(str, out)))
