x = [1, 2, 3, 4, 5, 6]
print(list(zip(*[iter(x)] * 2)))
print(list(zip(*[iter(x)] * 3)))
print(list(zip(*[[1, 2], [3, 4], [5, 6]])))
