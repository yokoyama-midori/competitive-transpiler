d = {"a": 1, "b": 2}
print(d.get("a"), d.get("z"), d.get("a") is None, d.get("z") is None)
v = d.get("b")
if v is not None:
    print(v + 10)
w = d.get("q")
print(w is None, w == None, w != None)
inv = {}
for k, val in d.items():
    inv[val] = k
print(inv.get(1), inv.get(3), sorted(inv.items()))
names = ["x", "y"]
pos = {n: i for i, n in enumerate(names)}
print(pos.get("y"), pos.get("w"), [pos.get(n) for n in ["x", "w", "y"]])
