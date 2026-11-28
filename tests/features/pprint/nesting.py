from pprint import pformat

rows = [(i, [i, i * 2, i * 3], {i: str(i) * 3}) for i in range(8)]
print(pformat(rows))
print(pformat(rows, width=30))
print(pformat(rows, width=10))
print(pformat({(2, "b"): [1.5, -2.25, 1e22], (1, "z"): [0.5, 2.0], (1, "a"): []}))
print(pformat([True, False, True]))
print(pformat({1: {2, 3}, 0: {9}}))
print(pformat([{"x": 1}, {"y": 2, "z": 3}] * 6))
print(pformat([1, 2] + [3, 4, 5] * 20))
print(pformat([[], [[]], [[], []]]))
print(pformat([(1,), (2,)]), pformat(()), pformat((1, 2)), pformat([(1, 2), (3, 4)] * 20))
print(pformat([2 ** 62, -(2 ** 62), 0, -1] * 8))
print(pformat([0.1, 1 / 3, 1e-7, 123456789.123456789, float(2 ** 53)] * 5))
print(pformat([[i] * 6 for i in range(12)], width=60, compact=True))
print(pformat({"a": [i for i in range(25)], "b": [i for i in range(25, 50)]}, compact=True, width=50))
print(pformat([("a", 1), ("b", 2)] * 12, compact=True))
print(pformat({i: i * i for i in range(30)}))
