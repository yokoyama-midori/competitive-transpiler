k = 10
xs = [1, 2, 3]
print([x * k for x in xs], [x + len(xs) for x in xs], [k for _ in range(3)])


def f(m):
    return [x * m for x in range(3)], [m for m in range(m)]


print(f(3))
a = 5
b = [a for a in range(3)]
print(a, b)
c = [1, 2]
d = [x for x in c]
d.append(3)
print(c, d)
rows = [[1, 2], [3, 4]]
copy_rows = [r for r in rows]
copy_rows[0].append(9)
print(rows)
