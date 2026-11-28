class Bag:
    def __init__(self, items):
        self.items = items
        self.scale = 10

    def __iter__(self):
        for x in self.items:
            yield x

    def scaled(self):
        for x in self.items:
            yield x * self.scale

    def evens(self, limit):
        for x in self.items:
            if x % 2 == 0 and x < limit:
                yield x


b = Bag([4, 7, 2, 9, 6])
print(list(b))
print(list(b.scaled()))
print(sum(b.evens(5)), list(b.evens(100)))
for v in b:
    print(v, end=" ")
print()
b.scale = 3
print(list(b.scaled()))
