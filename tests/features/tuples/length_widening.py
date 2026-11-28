# 長さの違う tuple を、同じ変数（リスト、deque）に入れると、要素は、長さが実行時に決まる tuple（tuple[int, ...]）になる
from collections import deque

ops = []
ops.append((1, 2))
ops.append((3, 4, 5, 6))
ops.append(())
for t in ops:
    print(len(t), t, sum(t))
a, b = ops[0]
print(a + b, ops[1][2], ops[1][-1])
try:
    x, y = ops[1]
except ValueError as e:
    print(e)

q = deque()
q.append((1, 2))
q.append((1, 2, 3))
first = q.popleft()
print(first, list(q), len(q))
q.append(first)
print(q)

pairs = []
for i in range(4):
    pairs.append(tuple(range(i)))
print(pairs, [len(p) for p in pairs])


def pick(flag):
    if flag == 1:
        return (1,)
    if flag == 2:
        return () if flag > 5 else (1, 2, 3)
    return None


print(pick(1), pick(2), pick(3))
