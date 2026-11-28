# dict の基本操作。挿入順を保つ
d = {"a": 1, "b": 2}
d["c"] = 3
d["a"] += 10
print(d, len(d), d["a"], "b" in d, "z" in d, "z" not in d)
print(d.get("a", 0), d.get("zzz", -1))
del d["b"]
print(d, list(d), list(d.keys()), list(d.values()), list(d.items()))
for k in d:
    print(k, d[k])
for k, v in d.items():
    print(k, v)
print(d.pop("a"), d.pop("nope", 99), d)
d.setdefault("x", 5)
d.setdefault("x", 6)
print(d, d.setdefault("y", 7))
e = {"x": 5}
d.update(e)
print(d == {"x": 5, "c": 3, "y": 7}, d != e, d == {"y": 7, "x": 5, "c": 3})
c = d.copy()
c["new"] = 0
print(len(d), len(c))
d.clear()
print(d, len(d), bool(d), bool(c))
order = {}
for i in [5, 3, 9, 1]:
    order[i] = i * i
del order[3]
order[3] = 0
print(order)
