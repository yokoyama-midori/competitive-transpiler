a = {1, 2}
b = a
c = a.copy()
b.add(3)
c.add(4)
print(sorted(a), sorted(b), sorted(c))


def add_all(s, xs):
    for x in xs:
        s.add(x)


add_all(a, [10, 20])
print(sorted(a), sorted(b), sorted(c))
d = set()
e = d
e.add("x")
print(d, e)
