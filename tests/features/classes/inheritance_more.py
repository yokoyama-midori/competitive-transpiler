class Counter:
    total = 0

    def __init__(self, name):
        self.name = name
        self.hits = 0
        Counter.total += 1

    def hit(self, n=1):
        self.hits += n
        return self

    def report(self):
        return f"{self.name}:{self.hits}"

    def __str__(self):
        return "Counter(" + self.report() + ")"

    def __eq__(self, other):
        return self.hits == other.hits

    def __lt__(self, other):
        return self.hits < other.hits


class Loud(Counter):
    def hit(self, n=1):
        super().hit(n * 2)
        return self

    def __str__(self):
        return "LOUD " + super().__str__()


class Quiet(Counter):
    pass


class Louder(Loud):
    def __init__(self, name, boost):
        super().__init__(name)
        self.boost = boost

    def hit(self, n=1):
        return super().hit(n + self.boost)


items = [Counter("a"), Loud("b"), Quiet("c"), Louder("d", 10)]
for it in items:
    it.hit().hit(3)
    print(it, it.report(), it.hits)
print(Counter.total, Loud.total)
print(sorted(items)[0], items[0] == items[2], items[1] < items[0])
best = items[0]
for it in items:
    if best < it:
        best = it
print(best)


def total_hits(cs):
    return sum(c.hits for c in cs)


print(total_hits(items), total_hits([Loud("x")]))
