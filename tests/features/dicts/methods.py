d = {"a": 1, "b": 2}
print(d.get("a", 0), d.get("zzz", -1), d.get("b", 99))
print(d.pop("a"), d.pop("nope", 99), d)
d.setdefault("x", 5)
d.setdefault("x", 6)
print(d, d.setdefault("y", 7), d.setdefault("b", 100))
e = {"x": 5}
d.update(e)
print(d == {"x": 5, "b": 2, "y": 7}, d != e)
c = d.copy()
c["new"] = 0
print(len(d), len(c))
print(list(d.keys()), list(d.values()), list(d.items()))
d.clear()
print(d, len(d), bool(d), bool(c))
f = {"k": [1]}
f.setdefault("k", []).append(2)
f.setdefault("j", []).append(3)
print(f)
