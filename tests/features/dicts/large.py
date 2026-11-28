n = 200000
d = {}
for i in range(n):
    d[i * 3 % 100003] = i
print(len(d), d[0], d[3])
total = 0
for k in d:
    total += k
print(total)
for i in range(0, 100003, 2):
    if i in d:
        del d[i]
print(len(d))
s = 0
for k, v in d.items():
    s += k + v
print(s)
