def op_sum(a, b):
    return a + b


def op_max(a, b):
    return a if a > b else b


class SegTree:
    def __init__(self, n, op, e):
        self.n = n
        self.op = op
        self.e = e
        self.d = [e] * (2 * n)

    def set(self, i, v):
        i += self.n
        self.d[i] = v
        while i > 1:
            i >>= 1
            self.d[i] = self.op(self.d[2 * i], self.d[2 * i + 1])

    def prod(self, l, r):
        sl = self.e
        sr = self.e
        l += self.n
        r += self.n
        while l < r:
            if l & 1:
                sl = self.op(sl, self.d[l])
                l += 1
            if r & 1:
                r -= 1
                sr = self.op(self.d[r], sr)
            l >>= 1
            r >>= 1
        return self.op(sl, sr)


a = SegTree(8, op_sum, 0)
b = SegTree(8, op_max, -1)
for i, v in enumerate([5, 3, 8, 1, 9, 2, 7, 4]):
    a.set(i, v)
    b.set(i, v)
print(a.prod(0, 8), a.prod(2, 5), b.prod(0, 8), b.prod(1, 4))
