class Factory:
    def make(self, n):
        values = [n]

        class Counter:
            def __init__(self, step):
                self.step = step

            def advance(self):
                values[0] += self.step
                return values[0]

            def other(self):
                return Counter(self.step + 1)

        return Counter(1)


factory = Factory()
a = factory.make(10)
b = factory.make(100)
c = a.other()
print(a.advance(), b.advance(), c.advance(), a.advance(), b.advance())
