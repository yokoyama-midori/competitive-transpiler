a = {"x": 1}
a.update({})
a.update({"y": 2})
a.update({"x": 10, "z": 3})
a.update(a)
print(a)
b: dict[str, int] = {}
b.update(a)
b["x"] = 0
print(a, b)
