a = [1, 2, 3]
b = a
b.append(4)
b[0] = 99
print(a, b, a is b)
c = a[:]
c.append(5)
print(a, c, a is c)
