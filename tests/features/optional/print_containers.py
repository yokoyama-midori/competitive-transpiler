a = [1, None, 3]
b = (None, "s", 2.5)
c = {1: None, 2: "x"}
print(a, b, c, a[1] is None, len(a), a.index(None), None in a)
print([None, None], [(1, None)], str(None), repr(None), f"{a[1]} {b[0]!r}", "{}".format(a[1]))
