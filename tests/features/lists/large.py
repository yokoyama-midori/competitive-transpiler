n = 1000000
a = [i * 7 % 1000003 for i in range(n)]
print(len(a), sum(a), min(a), max(a))
a.sort()
print(a[0], a[-1], a[n // 2])
b = a[::1000]
print(len(b), b[-1])
c = []
for i in range(200000):
    c.append(i)
while len(c) > 100000:
    c.pop()
print(len(c), c[-1])
