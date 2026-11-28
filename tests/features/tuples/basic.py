# tuple。型の混在した固定長で、展開代入ができる
t = (1, "a", 2.5)
print(t, t[0], t[1], t[-1], len(t))
a, b = 1, 2
a, b = b, a
print(a, b)
x, y, z = t
print(x, y, z)
pairs = [(1, "one"), (2, "two")]
for n, name in pairs:
    print(n, name)
print((1,), (), (1, (2, 3)))
nested = ((1, 2), (3, 4))
(p, q), (r, s) = nested
print(p, q, r, s)


def minmax(xs):
    return min(xs), max(xs)


lo, hi = minmax([3, 1, 2])
print(lo, hi)
print((1, 2) < (1, 3), (1, 2) == (1, 2), (1, 2) + (3,))
arr = [1, 2, 3]
arr[0], arr[2] = arr[2], arr[0]
print(arr)
i = 0
j = 1
i, j = j, i + j
print(i, j)
