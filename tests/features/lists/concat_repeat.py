a = [1, 2]
b = [3]
print(a + b, a + [], b + [], a * 0, a * 1, a * 3, 3 * a, 0 * a, -1 * a)
e: list[int] = []
print(e + e, e * 5, e + a, a + e)
m = [[0] * 2] * 3
m[0][0] = 7
print(m)
m2 = [[0] * 2 for _ in range(3)]
m2[0][0] = 7
print(m2)
z = [0] * 5
z[2] = 1
print(z, len(z), z.count(0))
s = [1] + [2] + [3] + [4, 5]
print(s)
x = a + b
x.append(100)
print(a, b, x)
