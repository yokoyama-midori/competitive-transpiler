# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/static_range_inversions_query
import sys

input = sys.stdin.readline


n, q = map(int, input().split())
a = list(map(int, input().split()))
vals = sorted(set(a))
index_of = {v: i + 1 for i, v in enumerate(vals)}
b = [index_of[x] for x in a]
k = len(vals)

queries = []
for i in range(q):
    l, r = map(int, input().split())
    queries.append((l, r, i))
block = max(1, int(n / max(1.0, q ** 0.5)))
queries.sort(key=lambda t: (t[0] // block, t[1] if (t[0] // block) % 2 == 0 else -t[1]))

tree = [0] * (k + 1)


def add(i, v):
    while i <= k:
        tree[i] += v
        i += i & -i


def prefix(i):
    s = 0
    while i > 0:
        s += tree[i]
        i -= i & -i
    return s


# Mo 法。窓 [cl, cr) の転倒数を cur に持つ
cl = 0
cr = 0
cur = 0
size = 0
ans = [0] * q
for l, r, idx in queries:
    while cl > l:
        cl -= 1
        cur += prefix(b[cl] - 1)
        add(b[cl], 1)
        size += 1
    while cr < r:
        cur += size - prefix(b[cr])
        add(b[cr], 1)
        size += 1
        cr += 1
    while cl < l:
        add(b[cl], -1)
        size -= 1
        cur -= prefix(b[cl] - 1)
        cl += 1
    while cr > r:
        cr -= 1
        add(b[cr], -1)
        size -= 1
        cur -= size - prefix(b[cr])
    ans[idx] = cur
print("\n".join(map(str, ans)))
