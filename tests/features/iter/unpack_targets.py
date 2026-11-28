for (a, b), c in [((1, 2), 3), ((4, 5), 6)]:
    print(a, b, c)
for i, (x, y) in enumerate([(1, 2), (3, 4)]):
    print(i, x, y)
for k, (a, b) in {"p": (1, 2)}.items():
    print(k, a, b)
for a, b in [[1, 2], [3, 4]]:
    print(a + b)
for [a, b] in [(1, 2)]:
    print(a, b)
for a, b, c in [(1, 2, 3)]:
    print(a + b + c)
for _, v in [(0, "x"), (1, "y")]:
    print(v)
