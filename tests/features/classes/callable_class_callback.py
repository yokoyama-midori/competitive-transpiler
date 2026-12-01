def combine(self, a, b):
    return self.bias + a + b


def negate(self, x):
    return -x


class Scale:
    op = combine

    def __init__(self, bias):
        self.bias = bias


class Key:
    op = negate


s = Scale(10)
print(list(map(s.op, [1, 2], [3, 4])))
k = Key()
print(sorted([1, 3, 2], key=k.op))
f = s.op
print(list(map(f, [5, 6], [7, 8])))
