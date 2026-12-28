def f():
    return 7


a = f()
f = a + 1
print(f)


class C:
    def __init__(self, x):
        self.x = x


c = C(5)
C = c.x + 2
print(C)
