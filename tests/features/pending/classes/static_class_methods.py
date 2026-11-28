# 期待する失敗: 出力の差
class MathUtil:
    calls = 0

    @staticmethod
    def gcd(a, b):
        while b:
            a, b = b, a % b
        return a

    @staticmethod
    def square(x):
        return x * x

    @classmethod
    def describe(cls):
        return "MathUtil"


class Temperature:
    def __init__(self, celsius):
        self.celsius = celsius

    @classmethod
    def from_fahrenheit(cls, f):
        return cls((f - 32) * 5 / 9)

    @staticmethod
    def is_freezing(c):
        return c <= 0


print(MathUtil.gcd(12, 18), MathUtil.square(7), MathUtil.describe())
t = Temperature.from_fahrenheit(212)
print(t.celsius, Temperature.is_freezing(t.celsius), Temperature(-5).celsius)
