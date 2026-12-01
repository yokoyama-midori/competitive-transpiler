def combine(self, a, b):
    return self.bias + a + b


def subtract(self, a, b):
    return self.bias + a - b


class Scale:
    op = combine

    def __init__(self, bias):
        self.bias = bias

    def apply(self, a, b):
        return self.op(a, b)


x = Scale(10)
print(x.apply(2, 3), x.op(2, 3), Scale.op(x, 2, 3))
f = x.op
Scale.op = subtract
print(x.op(9, 4), f(9, 4), Scale.op(x, 9, 4))


class Lambda:
    op = lambda self, x: self.value * x

    def __init__(self, value):
        self.value = value

z = Lambda(7)
print(z.op(6), Lambda.op(z, 6))
class Reverse(Scale):
    op = combine

r = Reverse(20)
print(r.apply(8, 3), r.op(8, 3), Reverse.op(r, 8, 3))
def get_value():
    return x

bound = get_value().op
x = Scale(999)
print(bound(9, 4), x.op(9, 4))
class Stored:
    op = bound

stored = Stored()
print(stored.op(9, 4), Stored.op(9, 4))
