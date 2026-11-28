a, *b = [1, 2, 3, 4]
print(a, b)
*c, d = [1, 2, 3, 4]
print(c, d)
e, *f, g = [1, 2, 3, 4, 5]
print(e, f, g)
h, *i, j = [7, 8]
print(h, i, j)
k, *l = [9]
print(k, l)
n, *rest = map(int, "3 10 20 30".split())
print(n, rest, sum(rest))
x, *ys = "a b c".split()
print(x, ys)
rows = [[1, 2, 3], [4, 5, 6]]
for first, *others in rows:
    print(first, others)
[p, *q] = [5, 6, 7]
print(p, q)
