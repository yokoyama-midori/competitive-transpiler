class Unused:
    RATIO = 16
    NAMES = ["a", "b"]

    def __init__(self, x):
        self.n = len(x)
        self.buckets = [[] for _ in range(self.n)]

    def size(self):
        return self.n * Unused.RATIO


class Base:
    LIMIT = 10


class Child(Base):
    def __init__(self):
        self.v = Base.LIMIT + 1


print(Child().v, Base.LIMIT)
