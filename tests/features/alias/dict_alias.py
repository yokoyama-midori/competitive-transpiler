d = {"a": 1}
e = d
e["b"] = 2
print(d, e, d is e)
f = dict(d)
f["c"] = 3
print(d, f)


def add(m):
    m["z"] = 26


add(d)
print(d)
