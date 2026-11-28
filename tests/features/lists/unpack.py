a, b, c = [1, 2, 3]
print(a, b, c)
x, y = [10, 20]
x, y = y, x
print(x, y)
(p, q), r = [1, 2], 3
print(p, q, r)
for i, (u, v) in enumerate([(1, 2), (3, 4)]):
    print(i, u, v)
m = [[1, 2], [3, 4]]
(a1, a2), (b1, b2) = m
print(a1, a2, b1, b2)
lst = [1, 2, 3]
lst[0], lst[2] = lst[2], lst[0]
print(lst)
i, j = 0, 2
lst[i], lst[j] = lst[j], lst[i]
print(lst)
f1, f2 = 0, 1
for _ in range(10):
    f1, f2 = f2, f1 + f2
print(f1, f2)
