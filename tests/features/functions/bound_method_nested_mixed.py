def nested():
    saved = []
    for n in range(3):
        left, right = [], []
        add_left, add_right = left.append, right.append
        add_left(n)
        add_right(n + 10)
        saved.append((left, right))
    print(saved)

class Worker:
    def __init__(self):
        self.factor = 3
    def calc(self, n):
        return self.factor * n
    def run(self, xs):
        factor, fn, data = self.factor, self.calc, xs
        print(factor, fn(4), data)
        self.factor = 5
        print(fn(4))

nested()
Worker().run([2, 4])

items = []
def effect(n):
    print('effect', n)
    return n

def mixed():
    x, append, y = effect(1), items.append, effect(2)
    append(x + y)
    print(items)

mixed()
