# copy.copy and copy.deepcopy on dict, defaultdict, deque, and set.
import copy
from collections import defaultdict, deque
from copy import deepcopy

d = defaultdict(int)
d[1] += 2
e = copy.copy(d)
e[1] += 5
e[9] += 1
print(sorted(d.items()), sorted(e.items()), e[9])

p = {"a": [1]}
q_ = copy.copy(p)
q_["b"] = [2]
q_["a"].append(3)
print(sorted(p.items()), sorted(q_.items()))

dq = deque([1, 2, 3])
dr = copy.copy(dq)
dr.append(4)
ds = deepcopy(dq)
ds.appendleft(0)
print(list(dq), list(dr), list(ds))

s1 = {1, 2}
s2 = copy.copy(s1)
s2.add(3)
s3 = deepcopy(s1)
s3.add(4)
print(sorted(s1), sorted(s2), sorted(s3))
