# Branches whose outcome is fixed by type (type(x) == T, isinstance): the untaken side is not type-checked


class Poly:
    def __init__(self, a):
        self.a = a

    def __mul__(self, other):
        if type(other) == int:
            return Poly([x * other for x in self.a])      # other は常に Poly: ここは通らない
        return Poly([x * y for x, y in zip(self.a, other.a)])


class Cnt:
    def __init__(self, v):
        self.v = v

    def add(self, other):
        if isinstance(other, int):
            return Cnt(self.v + other)                     # other は常に Cnt: ここは通らない
        return Cnt(self.v + other.v)


p = Poly([1, 2, 3]) * Poly([4, 5, 6])
c = Cnt(1).add(Cnt(2))
print(p.a, c.v)
