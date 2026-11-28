a, b = (1, 2)
(c, d), e = (3, 4), 5
f, (g, (h, i)) = 6, (7, (8, 9))
print(a, b, c, d, e, f, g, h, i)
a, b = b, a
print(a, b)
x, y, z = 1, 2, 3
x, y, z = z, x, y
print(x, y, z)
pairs = [(1, (2, 3)), (4, (5, 6))]
for p, (q, r) in pairs:
    print(p, q, r)


def f3():
    return 1, (2, 3), "s"


n, (m, k), s = f3()
print(n, m, k, s)
