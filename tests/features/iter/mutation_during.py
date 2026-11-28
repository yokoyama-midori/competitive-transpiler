xs = [1, 2, 3]
for x in xs:
    if x < 3:
        xs.append(x + 10)
    print(x, end=" ")
print()
print(xs)
ys = [1, 2, 3, 4]
for y in ys:
    ys.pop()
    print(y, end=" ")
print()
print(ys)
zs = [1, 2, 3]
for i in range(len(zs)):
    zs[i] *= 2
print(zs)
ws = [5, 6]
for w in ws:
    ws[0] = 100
    print(w, end=" ")
print()
ms = [[1], [2]]
for row in ms:
    row.append(0)
print(ms)
