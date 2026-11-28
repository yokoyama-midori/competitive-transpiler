d = {"a": 1, "b": 2}
d["c"] = 3
d["a"] += 10
d["b"] *= 5
d["c"] -= 1
print(d, len(d), d["a"], d["b"], d["c"])
d["a"] = d["a"] + d["b"]
d["z"] = d["a"] // 3
print(d)
del d["b"]
del d["z"]
print(d, "b" in d, "a" in d)
e = {}
e[1] = "x"
e[2] = "y"
e[1] = "z"
print(e, len(e))
del e[1]
del e[2]
print(e, len(e), bool(e))
