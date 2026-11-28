a = [10, 20, 30, 40, 50]
for i in range(-5, 5):
    print(i, a[i])
a[0] = 11
a[-1] = 55
a[2] += 5
a[-2] *= 2
print(a)
b = [[1, 2], [3, 4]]
b[0][1] = 20
b[-1][-1] += 1
b[1][0] -= 3
print(b, b[0][-1], b[-1][0])
idx = 2
a[idx] = a[idx - 1] + a[idx + 1]
a[len(a) - 1] = 0
print(a)
