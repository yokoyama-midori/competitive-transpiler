# 変換のオプション: --int-overflow=promote

def check(value, operand):
    a = value
    saved = a
    a += operand
    print(a, saved)
    a = value
    a -= operand
    print(a)
    a = value
    a *= operand
    print(a)
    a = value
    a &= operand
    print(a)
    a = value
    a |= operand
    print(a)
    a = value
    a ^= operand
    print(a)

for exponent in [62, 63, 64, 127, 128, 257]:
    value = (1 << exponent) + 19
    for operand in [0, 1, -1, 4294967295, -4294967295, (1 << 90) + 3, -((1 << 90) + 3)]:
        check(value, operand)
        check(-value, operand)
    for shift in [0, 1, 31, 32, 63, 64, 257, 300]:
        for sign in [1, -1]:
            a = sign * value
            saved = a
            a <<= shift
            print(a, saved)
            a = sign * value
            a >>= shift
            print(a)

x = (1 << 200) + 7

def change_global():
    global x
    x = 99
    return 3

x += change_global()
print(x)

items = [(1 << 200) + 7]
saved = items[0]
def change_item():
    items[0] = 100
    return 3
items[0] ^= change_item()
print(items[0], saved)

for value in [(1 << 200) + 7, -((1 << 200) + 7)]:
    for divisor in [3, -3, 1, -1, 1 << 70]:
        a = value
        a //= divisor
        b = value
        b %= divisor
        print(a, b)
