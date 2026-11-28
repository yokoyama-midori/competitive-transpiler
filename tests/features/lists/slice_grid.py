a = [0, 1, 2, 3, 4, 5]
idx = [-8, -6, -3, -1, 0, 1, 3, 5, 6, 9]
for i in idx:
    for j in idx:
        print(i, j, a[i:j])
for i in idx:
    print(i, a[i:], a[:i])
for k in [1, 2, 3, -1, -2, -3, 10, -10]:
    print(k, a[::k], a[1::k], a[:4:k], a[4:1:k], a[-1:-5:k])
e: list[int] = []
print(a[:], a[3:3], e[:], e[::-1], e[1:2])
b = a[:]
b[0] = 100
c = a[2:4]
c.append(99)
print(a, b, c)
