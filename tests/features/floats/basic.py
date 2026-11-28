# float の演算と表示（repr は最短の往復可能な表現）
x = 1.5
y = 2
print(x + y, x * y, x / y, y / 4, 7 / 2)
print(x // 1, 7.5 // 2, -7.5 // 2, 7.5 % 2, -7.5 % 2)
print(0.1 + 0.2, 1e16, 1e15, 1.0, 100.0, 1e-5, 0.0001, 123456789.123456789)
print(2 ** 0.5, 2.0 ** 3, 1 / 3, -0.0, 1e300 * 10)
print(float(3), float("2.5"), float("1e3"), float("inf"))
print(int(3.99), int(-3.99), int(True), int("42"), int(" -7 "))
print(round(2.5), round(3.5), round(-2.5), round(2.4), round(7))
print(abs(-2.5), abs(3), min(2, 1.5), max(1, 2.5))
print(1e22, 1.5e-7, 5e-324, 1.7976931348623157e308)
print(3.14 * 2, 10 / 4, 9.99 + 0.01)
