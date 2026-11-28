# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/point_add_range_sum
import sys

input = sys.stdin.readline


class BIT:
    def __init__(self, n):
        self.n = n
        self.tree = [0] * (n + 1)

    def add(self, i, x):
        i += 1
        while i <= self.n:
            self.tree[i] += x
            i += i & -i

    def sum(self, i):
        # [0, i) の和
        s = 0
        while i > 0:
            s += self.tree[i]
            i -= i & -i
        return s


n, q = map(int, input().split())
a = list(map(int, input().split()))
bit = BIT(n)
for i, x in enumerate(a):
    bit.add(i, x)
out = []
for _ in range(q):
    t, x, y = map(int, input().split())
    if t == 0:
        bit.add(x, y)
    else:
        out.append(bit.sum(y) - bit.sum(x))
print("\n".join(map(str, out)))
