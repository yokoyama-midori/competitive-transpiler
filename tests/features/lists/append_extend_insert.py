a = []
a.append(1)
a.append(2)
a.extend([3, 4])
a.extend([])
a.insert(0, 0)
a.insert(2, 99)
a.insert(100, 5)
a.insert(-1, 7)
a.insert(-100, -1)
print(a)
a.extend(a)
print(a, len(a))
b = [1]
b.extend(range(3))
print(b)
c = [[1]]
c.append([2, 3])
c.extend([[4], []])
print(c)
d = []
for i in range(3):
    d.append([i] * i)
print(d)
