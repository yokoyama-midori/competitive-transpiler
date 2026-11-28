# 反射演算: 左辺が int / float で、右辺がクラスのとき、右辺のクラスの __radd__、__rsub__、__rmul__ などが呼ばれる
# 左辺がクラスでも、そのクラスに __add__ などがなければ、右辺のクラスの反射メソッドが呼ばれる（yukicoder no2683 の ModInt）
# （メソッドの引数は、型が 1 通りの形にしてある。int と M の両方を受ける形は、別の制限）
MOD = 1000000007


class M:
    def __init__(self, x):
        self.x = x % MOD

    def __repr__(self):
        return f"M({self.x})"

    def __add__(self, other):
        return M(self.x + other)

    def __mul__(self, other):
        return M(self.x * other)

    __radd__ = __add__
    __rmul__ = __mul__

    def __rsub__(self, other):
        return M(other - self.x)

    def __sub__(self, other):
        return M(self.x - other)

    def __rtruediv__(self, other):
        return M(other * pow(self.x, MOD - 2, MOD))

    def __rpow__(self, other):
        return M(pow(other, self.x, MOD))

    def __rfloordiv__(self, other):
        return M(other // self.x)

    def __rmod__(self, other):
        return M(other % self.x)


a = M(5)
print(2 * a, 3 + a, 10 - a, 1 / a, 2 ** a, 20 // a, 17 % a)
print(a * 2, a + 3, a - 1)
print(2 * a + 3, (10 - a) * 2)


class Left:
    def __init__(self, v):
        self.v = v


class Right:
    def __init__(self, v):
        self.v = v

    def __radd__(self, other):
        return Right(other.v + self.v)


print((Left(1) + Right(2)).v)
