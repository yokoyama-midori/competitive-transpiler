def op_sum(a, b):
    return a + b


def op_min(a, b):
    return a if a < b else b


class Fold:
    def __init__(self, op, e, items):
        self.op = op
        self.e = e
        self.items = items

    def total(self):
        acc = self.e
        for x in self.items:
            acc = self.op(acc, x)
        return acc


print(Fold(op_sum, 0, [3, 1, 4, 1, 5]).total())
print(Fold(op_min, 10**9, [3, 1, 4, 1, 5]).total())
