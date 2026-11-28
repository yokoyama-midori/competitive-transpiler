import sys


class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))
        self.size = [1] * n
        self.groups = n

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        if self.size[a] < self.size[b]:
            a, b = b, a
        self.parent[b] = a
        self.size[a] += self.size[b]
        self.groups -= 1
        return True

    def same(self, a, b):
        return self.find(a) == self.find(b)


input = sys.stdin.readline
n, q = map(int, input().split())
uf = UnionFind(n)
for _ in range(q):
    t, a, b = map(int, input().split())
    if t == 0:
        uf.union(a, b)
    else:
        print(1 if uf.same(a, b) else 0)
print(uf.groups, sorted(uf.size[uf.find(i)] for i in range(n)))
