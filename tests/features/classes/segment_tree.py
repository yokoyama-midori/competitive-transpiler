class SegTree:
    def __init__(self, data):
        self.n = 1
        while self.n < len(data):
            self.n *= 2
        self.INF = float("inf")
        self.tree = [10**18] * (2 * self.n)
        for i, v in enumerate(data):
            self.tree[self.n + i] = v
        for i in range(self.n - 1, 0, -1):
            self.tree[i] = min(self.tree[2 * i], self.tree[2 * i + 1])

    def update(self, i, v):
        i += self.n
        self.tree[i] = v
        while i > 1:
            i //= 2
            self.tree[i] = min(self.tree[2 * i], self.tree[2 * i + 1])

    def query(self, l, r):
        res = 10**18
        l += self.n
        r += self.n
        while l < r:
            if l & 1:
                res = min(res, self.tree[l])
                l += 1
            if r & 1:
                r -= 1
                res = min(res, self.tree[r])
            l //= 2
            r //= 2
        return res


st = SegTree([5, 3, 8, 6, 2, 7])
print(st.query(0, 6), st.query(0, 3), st.query(3, 5))
st.update(4, 10)
print(st.query(0, 6), st.query(3, 6))
