import collections

d = collections.defaultdict(set)
d[1].add(2)
d[1].add(3)
d[2].add(4)
print(sorted(d[1]), sorted(d[2]))

x: int | None = 1
print(x)
