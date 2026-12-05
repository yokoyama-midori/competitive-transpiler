# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/permutation_group_order
import sys

input = sys.stdin.readline

MOD = 998244353


def compose(a, b):
    return [a[b[i]] for i in range(len(b))]


def inverse(p):
    n = len(p)
    q = [0] * n
    for i in range(n):
        q[p[i]] = i
    return q


class Level:
    # One level of the stabilizer chain: the orbit of the base point, a coset
    # representative for each orbit point (mapping the base point to it), and
    # the generators of the current group.
    def __init__(self, base, identity):
        self.orbit = [base]
        self.transversal = {base: identity}
        self.inv_transversal = {base: identity}
        self.generators = []

    def add(self, point, representative):
        self.orbit.append(point)
        self.transversal[point] = representative
        self.inv_transversal[point] = inverse(representative)


class GroupOrder:
    # Incremental Schreier-Sims. A generator is sifted through the stabilizer
    # chain. If it is not generated yet, it is added at the current level, the
    # orbit is extended, and the new Schreier generators are passed to the
    # stabilizer.
    def __init__(self, n):
        self.n = n
        self.identity = [i for i in range(n)]
        self.chain = []

    def is_identity(self, p):
        for i in range(self.n):
            if p[i] != i:
                return False
        return True

    def sift(self, g, start):
        for i in range(start, len(self.chain)):
            level = self.chain[i]
            base = level.orbit[0]
            image = g[base]
            if image not in level.transversal:
                return g, i
            g = compose(level.inv_transversal[image], g)
        return g, len(self.chain)

    def extend(self, g, level_index):
        # A failed sift leaves an element that is not generated yet. Add it at
        # this level, even if it fixes the base point, because its action on
        # the other orbit points can still extend the orbit.
        g, _ = self.sift(g, level_index)
        if self.is_identity(g):
            return
        if level_index == len(self.chain):
            base = 0
            while g[base] == base:
                base += 1
            self.chain.append(Level(base, self.identity))
        level = self.chain[level_index]
        old_size = len(level.orbit)
        level.generators.append(g)
        for pos in range(old_size):
            self.add_image(level_index, level, level.orbit[pos], g)
        pos = old_size
        while pos < len(level.orbit):
            point = level.orbit[pos]
            pos += 1
            for s in level.generators:
                self.add_image(level_index, level, point, s)

    def add_image(self, level_index, level, point, s):
        image = s[point]
        if image not in level.transversal:
            level.add(image, compose(s, level.transversal[point]))
        else:
            # Schreier generator: it fixes the base point of this level and
            # belongs to the stabilizer.
            schreier = compose(level.inv_transversal[image],
                               compose(s, level.transversal[point]))
            self.extend(schreier, level_index + 1)

    def order(self):
        result = 1
        for level in self.chain:
            result = result * len(level.orbit) % MOD
        return result


n, k = map(int, input().split())
group = GroupOrder(n)
for _ in range(k):
    group.extend([int(x) for x in input().split()], 0)
print(group.order())
