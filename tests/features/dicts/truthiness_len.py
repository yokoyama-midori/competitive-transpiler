d: dict[str, int] = {}
print(bool(d), not d, len(d))
if d:
    print("never")
else:
    print("empty")
d["a"] = 1
print(bool(d), not d, len(d))
if d:
    print("nonempty")
d.pop("a")
print(bool(d), len(d))
nested = {"a": {}}
print(bool(nested), bool(nested["a"]), len(nested["a"]))
