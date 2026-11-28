# 整数の算術。// と % は Python の意味（床除算、除数と同じ符号の剰余）
a = 17
b = 5
print(a + b, a - b, a * b, a // b, a % b)
print(-a // b, -a % b, a // -b, a % -b)
print(a / b, 2 ** 10, 2 ** 0, 3 ** 4)
print(a & b, a | b, a ^ b, a << 2, a >> 1, ~a)
print(-a, +a, abs(-a))
x = 7
x += 3
x -= 1
x *= 2
x //= 4
x %= 3
print(x)
print(1 < 2 < 3, 3 > 2 > 2, 1 == 1.0, 2 != 3)
print(True + True, True * 5, 10 - False)
