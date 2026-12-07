def make(n):
    return [[None] * n for _ in range(n)]

a = make(3)
a[0][0] = 5
print(a[0][0], a[1][1], a[0][1])
