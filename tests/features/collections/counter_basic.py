from collections import Counter

c = Counter("abracadabra")
print(c["a"], c["b"], c["z"], len(c))
print(c)
print(c.most_common(2), c.most_common())
print(c.most_common(0), Counter().most_common(1))
print(sorted(c.items()), sorted(c.keys()), sorted(c.values()))
print(sorted(c.elements()), c.total())

d = Counter([3, 1, 3, 2, 3, 1])
print(d, d.most_common(1)[0][0], d.most_common(1)[0][1])
d.update([1, 1, 5])
print(d[1], d[5], d[9], len(d))
d.update({1: 10, 7: 2})
print(sorted(d.items()))
d.subtract([3, 3])
print(d[3])
e = Counter()
for w in "the cat the dog the end".split():
    e[w] += 1
print(e, e["the"], "cat" in e, "fox" in e, e.get("fox", -1), len(e))
print(Counter(), Counter([]), bool(Counter()), bool(e))
print(dict(Counter("aab")))
f = Counter(map(int, "1 2 2 3 3 3".split()))
print(f.most_common(), max(f.values()), sum(f.values()))
