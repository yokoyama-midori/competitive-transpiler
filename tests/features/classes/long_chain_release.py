class Cell:
    def __init__(self, v, below):
        self.v = v
        self.below = below


def build(n):
    top = None
    for i in range(n):
        top = Cell(i, top)
    return top


def depth(c):
    d = 0
    while c is not None:
        d += 1
        c = c.below
    return d


chain = build(200000)
print(depth(chain))
chain = build(100000)
print(depth(chain))
