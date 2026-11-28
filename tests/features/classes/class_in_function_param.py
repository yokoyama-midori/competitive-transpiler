class Base:
    def name(self):
        return "base"


def solve(k, items):
    limit = k * 2

    class Item(Base):
        def __init__(self, x):
            self.x = x

        def ok(self):
            return self.x <= limit

        def scaled(self):
            return self.x * k

    objs = [Item(x) for x in items]
    print([o.ok() for o in objs], [o.scaled() for o in objs], objs[0].name())


solve(3, [1, 6, 7])
