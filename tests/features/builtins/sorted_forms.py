print(sorted([3, 1, 2]), sorted((3, 1, 2)), sorted({3, 1, 2}), sorted({3: "a", 1: "b"}), sorted("cab"))
print(sorted([3, 1, 2], reverse=True), sorted("cab", reverse=True), sorted(x for x in [3, 1, 2]))
print(sorted(["b", "A", "a", "B"]), sorted([2.5, -1.0, 0.0]), sorted([(2, "a"), (1, "b")]), sorted([[2], [1, 5], []]))
a = [3, 1, 2]
b = sorted(a)
b.append(0)
print(a, b, sorted(a) == sorted(sorted(a)))
print(sorted(set("hello")), sorted({"b": 1, "a": 2}.items()), sorted({1: [2], 0: [1]}.values()))
print(sorted([True, False]), sorted(range(5), reverse=True))
