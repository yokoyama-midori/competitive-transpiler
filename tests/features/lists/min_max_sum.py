print(min([3, 1, 2]), max([3, 1, 2]), sum([3, 1, 2]), min([1.5, 0.5]), max([1.5, 0.5]), sum([1.5, 0.5]))
print(min(["b", "a", "c"]), max(["b", "a", "c"]), min([(2, 1), (1, 9)]), max([(2, 1), (1, 9)]))
print(min([5]), max([5]), sum([5]), sum([True, True]), min([True, False]), max([[1], [2, 0]]))
print(min(4, 2, 8), max(4, 2, 8), min(2.5, 1.5), max(1.5, 2.5), min("b", "a"), max("b", "a", "c"))
e: list[int] = []
print(sum(e), len(e))
vals = [4, 4, 1, 1]
print(vals.index(min(vals)), vals.index(max(vals)))
