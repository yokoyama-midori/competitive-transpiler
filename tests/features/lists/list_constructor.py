a = [1, 2, 3]
b = list(a)
b.append(4)
print(a, b)
print(list("abc"), list(range(4)), list(range(2, 10, 3)), list(range(5, 0, -2)), list({1: "a", 2: "b"}), sorted(list({3, 1, 2})))
print(list(map(int, ["1", "2"])), list(map(str, [1, 2])), list(map(float, ["1.5"])), list(reversed([1, 2])))
words = "a b c".split()
print(list(words), len(list(words)))
e: list[int] = []
print(list(e), list(e) == [])
