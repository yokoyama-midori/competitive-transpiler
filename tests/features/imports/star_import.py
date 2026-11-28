from collections import *
from math import *
from heapq import *
from itertools import *

d = defaultdict(list)
d["a"].append(1)
d["b"].append(2)
print(sorted(d.items()))
q = deque([1, 2, 3])
q.appendleft(0)
print(list(q))
print(Counter("abracadabra").most_common(2))
print(gcd(12, 18), floor(2.5), sqrt(16.0), pi > 3)
h = []
heappush(h, 3)
heappush(h, 1)
heappush(h, 2)
print(heappop(h), heappop(h))
print(list(permutations([1, 2, 3], 2))[:3], list(chain([1], [2, 3])))
