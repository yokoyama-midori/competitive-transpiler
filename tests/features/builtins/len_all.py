print(len(""), len("abc"), len([]), len([1, 2]), len({}), len({1: 2}), len({1}), len((1, 2, 3)), len(()))
e1: list[int] = []
e2: dict[int, int] = {}
e3: set[int] = set()
print(len(e1), len(e2), len(e3), len("a" * 100), len([0] * 1000), len(range(10)), len(range(0)), len(range(1, 10, 3)))
