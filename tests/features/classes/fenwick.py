class BIT:
    def __init__(self, n):
        self.n = n
        self.tree = [0] * (n + 1)

    def add(self, i, v):
        i += 1
        while i <= self.n:
            self.tree[i] += v
            i += i & -i

    def sum(self, i):
        s = 0
        while i > 0:
            s += self.tree[i]
            i -= i & -i
        return s

    def range_sum(self, l, r):
        return self.sum(r) - self.sum(l)


bit = BIT(8)
for i, v in enumerate([5, 3, 7, 9, 6, 4, 1, 2]):
    bit.add(i, v)
print(bit.sum(8), bit.range_sum(2, 5), bit.range_sum(0, 1))
bit.add(3, -9)
print(bit.range_sum(2, 5), bit.sum(4))
