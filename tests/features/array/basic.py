from array import array

a = array("i", [3, 1, 2])
a.append(10)
a.extend([20, 30])
a.insert(1, 99)
print(len(a), a[0], a[-1], a[1:3].tolist(), a.tolist())
print(a.pop(), a.pop(0), a.count(99), a.index(2), sum(a), max(a), min(a), sorted(a), 99 in a, 5 in a)
a.remove(99)
a.reverse()
for i, x in enumerate(a):
    a[i] = x * 2
print(a.tolist(), a.typecode, a.itemsize, array("q").itemsize, array("B").itemsize)
b = array("I", [0]) * 6
b[2] = 7
c = b + array("I", [1, 2])
d = c[2:5]
print(b.tolist(), c.tolist(), d.tolist(), len(d), list(d), tuple(d))
e = array("d", [1, 2.5, 3])
e.append(4)
print(e.tolist(), sum(e), e[1] * 2)
f = array("B", range(5))
f.fromlist([9, 8])
print(f.tolist(), list(f), [x + 1 for x in f], max(f))
big = array("I", [0]) * 1000001
big[1000000] = 5
print(len(big), sum(big), big[-1])
g = array("i")
for i in range(5):
    g.append(i * i)
print(g.tolist(), g == array("i", [0, 1, 4, 9, 16]), g[::2].tolist())
h = array("h", (1, 2, 3))
h += array("h", [4])
print(h.tolist(), array("b", [-128, 127]).tolist(), array("l", [2**62]).tolist(), array("q", (2**40,)).tolist())
