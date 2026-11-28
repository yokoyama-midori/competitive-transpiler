class Unused:
    def __init__(self, x):
        n = len(x)
        self.n = n
        self.s = [[0] * (n + 1) for _ in range(n + 1)]

    def get(self):
        return self.n


class Used:
    def __init__(self, k):
        self.k = k

    def double(self):
        return self.k * 2


print(Used(21).double())
