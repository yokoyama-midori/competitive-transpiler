t = (1, "a", 2.5, [1], True)
a, b, c, d, e = t
print(a + 1, b + "x", c * 2, d + [2], e or False)
ts = [(1, "a"), (2, "b")]
print([n for n, s in ts], [s for n, s in ts])
