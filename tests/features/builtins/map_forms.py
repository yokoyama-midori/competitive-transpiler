print(list(map(int, ["1", "2", "3"])), list(map(float, ["1.5", "2"])), list(map(str, [1, 2, 3])))
print(list(map(int, "123")), sum(map(int, "123")), list(map(str, {1, 2})) == ["1", "2"], list(map(int, [1.7, 2.9])))
print(list(map(float, [1, 2])), max(map(int, ["3", "10", "2"])))
for x in map(int, ["4", "5"]):
    print(x * 2, end=" ")
print()
print(sorted(map(int, "3 1 2".split())), [x + 1 for x in map(int, ["1", "2"])], len(list(map(str, range(5)))))
print(list(map(str, [[1], [2, 3]])), list(map(str, ["a", "b"])))
