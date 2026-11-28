a = [3, 1, 2]
b = a
a.sort()
print(a, b)
a.reverse()
print(a, b)
c = sorted(a)
c.append(0)
print(a, c)
d = list(reversed(a))
d.append(1)
print(a, d)
