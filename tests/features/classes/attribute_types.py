class Record:
    def __init__(self, name, score, tags):
        self.name = name
        self.score = score
        self.tags = tags
        self.ratio = 0.5
        self.table = {}
        self.matrix = [[0] * 3 for _ in range(2)]
        self.flag = False

    def describe(self):
        return f"{self.name}:{self.score:.1f}:{len(self.tags)}:{self.ratio}"

    def touch(self, key, value):
        self.table[key] = value
        self.matrix[1][2] += value
        self.flag = not self.flag
        self.score *= 2


r = Record("ann", 1.5, ["a", "b"])
r.touch("k", 7)
r.touch("j", 1)
print(r.describe(), r.table, r.matrix, r.flag, r.score)
print(r.tags, r.name.upper(), r.ratio * 4)
