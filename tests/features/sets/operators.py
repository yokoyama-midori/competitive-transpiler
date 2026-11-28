a = {1, 2, 3, 4}
b = {3, 4, 5}
e: set[int] = set()
print(sorted(a | b), sorted(a & b), sorted(a - b), sorted(b - a), sorted(a ^ b))
print(sorted(a | e), sorted(a & e), sorted(a - e), sorted(e - a), sorted(a ^ e), sorted(e | e))
print(sorted(a | a), sorted(a & a), sorted(a - a), sorted(a ^ a))
print(sorted(a.union(b)), sorted(a.intersection(b)), sorted(a.difference(b)), sorted(a.symmetric_difference(b)))
c = a | b
c.add(100)
print(sorted(a), sorted(b), sorted(c))
print(sorted({1, 2} | {2, 3} | {3, 4}), sorted(({1, 2, 3} & {2, 3, 4}) - {3}))
