from collections import Counter

a = Counter("aabbb")
b = Counter("abbcc")
print(sorted((a + b).items()))
print(sorted((a - b).items()))
print(sorted((a & b).items()))
print(sorted((a | b).items()))
print(sorted((+a).items()), sorted((-a).items()))

c = Counter([1, 1, 2, 3])
c.subtract(Counter([1, 1, 1, 4]))
print(sorted(c.items()))
print(sorted((-c).items()), sorted((+c).items()))

d = Counter({"a": 1})
e = d
d += Counter({"a": 2, "b": 3})
print(sorted(d.items()), sorted(e.items()))
d -= Counter({"a": 1})
print(sorted(d.items()), sorted(e.items()))
d |= Counter({"b": 10, "c": 1})
print(sorted(d.items()), sorted(e.items()))
d &= Counter({"b": 2, "c": 5})
print(sorted(d.items()), sorted(e.items()))
print((a + b)["a"], (a - b)["c"], len(a | b), bool(a - a))
