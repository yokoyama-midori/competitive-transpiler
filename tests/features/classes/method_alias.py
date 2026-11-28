# class 本体の `別名 = メソッド名` は、そのメソッドの別名（yukicoder の `__repr__ = __str__`）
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
