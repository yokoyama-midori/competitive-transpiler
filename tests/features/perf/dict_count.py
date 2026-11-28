d = {}
x = 12345
for _ in range(1000000):
    x = (x * 1103515245 + 12345) % 2147483648
    k = x % 1000
    d[k] = d.get(k, 0) + 1
print(len(d), max(d.values()), sum(d.values()))
