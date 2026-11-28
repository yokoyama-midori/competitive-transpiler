class Counter:
    def __init__(self, start=0):
        self.value = start
        self.history = []

    def add(self, n):
        self.value += n
        self.history.append(n)
        return self.value

    def reset(self):
        self.value = 0
        self.history.clear()

    def total(self):
        return sum(self.history)


c = Counter()
print(c.add(5), c.add(3), c.value, c.history, c.total())
d = Counter(10)
d.add(1)
alias = d
alias.add(100)
print(d.value, alias.value, d is alias, c is d)
c.reset()
print(c.value, c.history)
c.value = 42
print(c.value)
