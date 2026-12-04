# 変換のオプション: --int-overflow=promote
def check(a, b):
    original = a
    a += b
    print(a, original)
    a -= b
    print(a, original)
    a *= b
    print(a, original)

for a, b in [((1 << 70) + 4, 7), (-(1 << 70), -7), ((1 << 126) - 1, 2), (1 << 200, 9), (1 << 63, 0), (-(1 << 63), -1)]:
    check(a, b)

v = (1 << 70) + 4
v += 7
v -= 10
v *= -3
print(v)
w = (1 << 126) - 1
w *= 4
w += 3
w -= 5
print(w)
