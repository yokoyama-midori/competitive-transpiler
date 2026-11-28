a = [1, 2, 3, 4, 5]
a[1:3] = [9]
print(a)
a[:0] = [7, 7]
a[len(a):] = [0, 0]
print(a)
a[::2] = [0] * len(a[::2])
print(a)
a[:] = [1, 2, 3]
print(a)
b = list("abc")
b[1:2] = "xyz"
print(b)
c = [1, 2, 3, 4, 5, 6]
c[1:5:2] = [10, 20]
print(c)
c[::-1] = [6, 5, 4, 3, 2, 1]
print(c)
a[10:20] = [8]
print(a)
a[1:1] = [5, 5]
a[4:2] = [4]
print(a)
x = [1, 2, 3]
x[:] = x
x[1:] = x
print(x)
d = [[1], [2]]
d[0:1] = [[3, 4], [5]]
print(d)
del c[1:3]
print(c)
del c[::2]
print(c)
del x[:1], d[-1:]
print(x, d)
e = [1, 2, 3, 4]
e[1:3] = (7, 8, 9)
e[-1:] = range(2)
print(e)
