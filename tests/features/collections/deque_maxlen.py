from collections import deque

q = deque(maxlen=3)
for i in range(6):
    q.append(i)
    print(q, len(q))
r = deque([1, 2, 3, 4, 5], 3)
print(r)
r.appendleft(0)
print(r)
r.extend([8, 9])
print(r)
z = deque([1, 2], maxlen=0)
z.append(5)
print(z, len(z))
u = deque([1, 2, 3], maxlen=None)
u.append(4)
print(u)
