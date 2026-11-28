from collections import deque


def drain(q, k):
    out = []
    while q and k > 0:
        out.append(q.popleft())
        k -= 1
    return out


def make(n):
    q = deque()
    for i in range(n):
        q.append(i * i)
    return q


a = make(5)
print(drain(a, 2), a, len(a))
b = make(3)
b.appendleft(-1)
print(drain(b, 10), b)
