import collections
from collections import defaultdict, deque

C = collections.defaultdict(collections.deque)
C["a"].append(1)
C["a"].append(2)
C["b"].appendleft(5)
print(sorted((k, list(v)) for k, v in C.items()))
print(C["a"].popleft(), len(C["a"]), len(C["zzz"]), sorted(C.keys()))
D = defaultdict(deque)
for u, v in [(1, 2), (1, 3), (2, 3)]:
    D[u].append(v)
    D[v].append(u)
print({k: list(D[k]) for k in sorted(D)})
