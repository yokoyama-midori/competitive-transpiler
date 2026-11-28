x = 1
a = []
for _ in range(1000000):
    x = (x * 1103515245 + 12345) % 1000000007
    a.append(x)
a.sort()
print(a[0], a[len(a) // 2], a[-1])
b = sorted(a, reverse=True)
print(b[0], b[-1])
