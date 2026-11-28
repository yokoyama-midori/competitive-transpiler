MOD = 998244353


class ModInt:
    def __init__(self, v):
        self.v = v % MOD

    def __add__(self, o):
        return ModInt(self.v + o.v)

    def __mul__(self, o):
        return ModInt(self.v * o.v)

    def __pow__(self, e):
        result = ModInt(1)
        base = ModInt(self.v)
        while e > 0:
            if e & 1:
                result = result * base
            base = base * base
            e >>= 1
        return result

    def inv(self):
        return self ** (MOD - 2)

    def __str__(self):
        return str(self.v)


a = ModInt(123456789)
b = ModInt(987654321)
print(a + b, a * b, a ** 10, (a * a.inv()), b.inv() * b)
