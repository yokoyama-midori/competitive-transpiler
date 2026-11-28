class Acc:
    def __init__(self, *start):
        self.items = list(start)

    def push(self, *vals):
        for v in vals:
            self.items.append(v)
        return len(self.items)

    def pair(self, a, b):
        return a - b


acc = Acc(1, 2)
print(acc.push(), acc.push(3), acc.push(*[4, 5]), acc.items)
print(acc.pair(*(9, 4)), Acc(*[7, 8, 9]).items)
