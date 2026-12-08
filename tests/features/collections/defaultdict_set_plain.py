from collections import defaultdict

d = defaultdict(set)
d[1].add(2)
d[1].add(3)
print(len(d[1]), len(d))
