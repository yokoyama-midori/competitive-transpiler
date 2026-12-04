a = list(range(2, 15, 3))
b = list(range(9, -3, -2))
c = list(range(5, 1))
print(a, b, c)
x = [[1]]
y = x * 3
y[0].append(2)
print(x, y, x * 0, x * -2)
z = list(a)
z.append(99)
print(a, z)
