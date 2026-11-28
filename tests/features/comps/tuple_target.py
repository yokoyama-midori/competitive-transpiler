pairs = [(1, "a"), (2, "b"), (3, "c")]
print([n for n, s in pairs], [s for n, s in pairs], [(s, n) for n, s in pairs], [n * 2 for n, _ in pairs])
nested = [((1, 2), 3), ((4, 5), 6)]
print([a + b + c for (a, b), c in nested])
d = {"x": 1, "y": 2}
print([k + str(v) for k, v in d.items()], [v for k, v in d.items() if v > 1])
print([(i, c) for i, c in enumerate("abc")])
print([(a, b) for a, b in zip([1, 2, 3], "xyz")], [a + b for a, b in zip([1, 2], [10, 20])])
