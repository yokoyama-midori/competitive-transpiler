def rows():
    return [[1, 2], [3]]

print(list(map(tuple, rows())))
f = tuple
print(f([4, 5]))
print(tuple((6, 7)))
