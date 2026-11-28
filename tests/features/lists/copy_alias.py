a = [1, 2, 3]
b = a
c = a.copy()
d = a[:]
e = list(a)
f = a + []
b.append(4)
print(a, b, c, d, e, f)
c.append(5)
d.append(6)
print(a, c, d)
print(a == b, a == c, a == d)
nested = [[1], [2]]
shallow = nested.copy()
shallow[0].append(9)
shallow.append([3])
print(nested, shallow)
sl = nested[:]
sl[1].append(8)
print(nested, sl)
