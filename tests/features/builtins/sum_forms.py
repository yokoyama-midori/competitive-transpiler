print(sum([1, 2, 3]), sum([0]), sum([-1, 1]), sum([True, True, False]), sum(range(10)), sum(x for x in range(4)))
print(sum([0.5, 1.5]), sum([0.1] * 10), sum([0.1, 0.2, 0.3]), sum([1e100, 1.0, -1e100]), sum([1.5]), sum([-0.0]))
print(sum({1, 2, 3}), sum({1: 10, 2: 20}), sum({1: 10, 2: 20}.values()), sum((1, 2, 3)), sum([x * 0.1 for x in range(10)]))
e: list[int] = []
print(sum(e), sum([[1, 2], [3]][0]), sum([len(w) for w in ["a", "bb"]]))
print(sum([float(i) for i in range(1, 11)]) / 10, sum([0.1 * i for i in range(20)]))
