class Counter:
    def __init__(self, step):
        self.step = step

    def add(self, x):
        return x + self.step

    def twice(self, x):
        add = self.add
        return add(add(x))


def apply_twice(owner, x):
    f = owner.add
    return f(f(x))


c = Counter(3)
print(c.twice(1))
print(apply_twice(c, 1))
