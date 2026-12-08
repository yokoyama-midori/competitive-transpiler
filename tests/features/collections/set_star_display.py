a = [1, 2, 3]
b = {3, 4}
print(sorted({*a, 5}))
print(sorted({*b, *a}))
print(sorted({*range(3), 10}))
