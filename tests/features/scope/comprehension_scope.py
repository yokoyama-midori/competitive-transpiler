x = "outer"
squares = [x * x for x in range(4)]
print(x, squares)
y = 10
vals = [y + i for i in range(3)]
print(y, vals)
i = "i-outer"
pairs = [(i, j) for i in range(2) for j in range(i + 1)]
print(i, pairs)
n = 3
nested = [[n * r + c for c in range(n)] for r in range(n)]
print(n, nested)
total = sum([k for k in range(5)])
k = "after"
print(total, k)


def f():
    z = 5
    return [z + w for w in range(3)], z


print(f())
