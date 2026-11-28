import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict, deque, Counter

lower_bound = lb = bisect_left
upper_bound = bisect_right
DD = defaultdict
DQ = deque
C = Counter
File = sys.stdin

a = [1, 3, 3, 5, 7]
print(lower_bound(a, 3), lb(a, 4), upper_bound(a, 3))
d = DD(int)
d["x"] += 2
d["y"] += 5
print(sorted(d.items()))
q = DQ([1, 2])
q.append(3)
print(list(q), C("aab").most_common(1))
line = File.readline()
print(line.strip())
