from queue import deque

d = deque([1, 2])
d.append(3)
d.appendleft(0)
print(len(d), d[0], d[-1])
