a = [20, 30, 40]
i = 1
a[i] -= a[i] // 3
print(a)
a[-1] += a[-1] * 2 + a[-1]
print(a)
b = [10]
def change():
    b[0] = 100
    return 2
b[0] += change() + b[0]
print(b)
c = [1, 2]
def index():
    c[0] = 7
    return 0
c[index()] += c[0]
print(c)
