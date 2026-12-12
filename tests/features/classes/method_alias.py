# An alias assigned in the class body (e.g. __repr__ = __str__) refers to the same method
class P:
    def __init__(self, x):
        self.x = x

    def __str__(self):
        return f"P({self.x})"

    __repr__ = __str__

    def total(self):
        return self.x * 2

    double = total


p = P(3)
print(p, repr(p), str(p), [p], {"k": p})
print(p.total(), p.double())
