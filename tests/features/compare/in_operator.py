print(3 in [1, 2, 3], 4 in [1, 2, 3], 4 not in [1, 2, 3], 3 not in [1, 2, 3])
print("a" in "abc", "" in "abc", "abcd" in "abc", "bc" in "abc", "x" not in "abc", "" in "")
print("k" in {"k": 1}, "z" in {"k": 1}, 1 in {1, 2}, 3 in {1, 2}, "k" not in {"k": 1})
print((1, 2) in [(1, 2), (3, 4)], (2, 1) in [(1, 2), (3, 4)])
print([1] in [[1], [2]], [3] in [[1], [2]], 2.0 in [1, 2, 3], 1 in [1.5, 1.0])
print(True in [1, 2], 2 in [True, False], 0 in [False])
e: list[int] = []
print(1 in e, 1 not in e)
