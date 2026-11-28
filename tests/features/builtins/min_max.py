print(min(3, 1, 2), max(3, 1, 2), min(1, 2), max(1, 2), min(5, 5), max(5, 5))
print(min([4, 2, 8]), max([4, 2, 8]), min("b", "a", "c"), max("b", "a", "c"), min("hello"), max("hello"))
print(min((2, "b"), (1, "z")), max((2, "b"), (2, "c")), min([(1, 2), (1, 1)]), max([[1], [1, 0]]))
print(min(0.0, -0.0), min(-0.0, 0.0), max(0.0, -0.0), max(-0.0, 0.0))
print(min(1.5, 0.5, 2.5), max(1.5, 0.5, 2.5), min([2.5, -1.5]), max([2.5, -1.5]))
print(min([True, False]), max([True, False]), min(True, False), max(1, 2, 3, 4, 5, 6, 7))
words = ["pear", "fig", "banana"]
print(min(words), max(words), min(len(w) for w in words), max(len(w) for w in words))
print(min({3, 1, 2}), max({3, 1, 2}), min({"b": 1, "a": 2}), max({"b": 1, "a": 2}))
