class Tracker:
    count = 0
    names = []

    def __init__(self, label):
        self.label = label
        self.count = self.count + 1
        self.names = self.names + [label]
        self.cells = [[0] * 2 for _ in range(2)]

    def bump(self):
        self.count += 10
        self.cells[1][1] = self.count
        return self.count


a = Tracker("a")
b = Tracker("b")
print(a.count, b.count, a.names, b.names, Tracker.count, Tracker.names)
print(a.bump(), a.cells, b.cells)
