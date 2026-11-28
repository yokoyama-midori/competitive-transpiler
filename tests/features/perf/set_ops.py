s = set()
x = 7
for _ in range(500000):
    x = (x * 48271) % 2147483647
    s.add(x % 100000)
print(len(s))
c = 0
for v in range(100000):
    if v in s:
        c += 1
print(c)
