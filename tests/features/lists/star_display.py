a = [1, 2, 3]
print([*a], [*a, 4], [0, *a], [0, *a, 4, *a])
print([*range(3)], [*"abc"], [*map(int, "1 2".split())])
print([*[]] == [], [*{5: 1, 6: 2}], [*sorted([3, 1, 2]), 9])
b = [*a]
b.append(5)
print(a, b)
