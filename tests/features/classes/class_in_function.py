def main():
    MOD = 998244353
    n = 5

    class BIT:
        def __init__(self, size):
            self.n = size
            self.tree = [0] * (size + 2)

        def update(self, i, v):
            while i <= self.n:
                self.tree[i] = (self.tree[i] + v) % MOD
                i += i & -i

        def query(self, i):
            s = 0
            while i > 0:
                s = (s + self.tree[i]) % MOD
                i -= i & -i
            return s

    bit = BIT(n)
    for i in range(1, n + 1):
        bit.update(i, i * 1000000)
    print(bit.query(n), bit.query(2), MOD)

    class Counter2:
        def __init__(self):
            self.v = 0

        def inc(self):
            self.v += n
            return self.v

    c = Counter2()
    c.inc()
    print(c.inc())


main()
