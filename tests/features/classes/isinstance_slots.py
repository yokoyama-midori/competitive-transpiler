class A:
    __slots__ = ("x",)

    def __init__(self, x):
        self.x = x


class B(A):
    pass


a, b = A(1), B(2)
print(isinstance(a, A), isinstance(b, A), isinstance(a, B), isinstance(b, B), type(b).__name__, a.x + b.x)
