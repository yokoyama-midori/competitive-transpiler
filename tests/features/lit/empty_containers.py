a: list[int] = []
b: dict[str, int] = {}
c: set[int] = set()
print(a, b, c, len(a), len(b), len(c))
print(bool(a), bool(b), bool(c))
a.append(1)
b["k"] = 1
c.add(1)
print(a, b, c)
