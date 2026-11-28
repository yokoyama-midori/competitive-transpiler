d = {"a": 1, "b": 2}
e = dict(d)
e["c"] = 3
d["a"] = 100
print(d, e, d is e, d == e)
f = dict(e)
f.pop("a")
print(e, f)
g = dict({1: [1], 2: []})
g[2].append(5)
print(g)
