# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/ordered_set
import sys
from bisect import bisect_left, bisect_right

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))
queries = []
for _ in range(q):
    t, x = map(int, input().split())
    queries.append((t, x))

# オフラインで、出てくる値を座標圧縮し、Fenwick 木で個数を数える
xs = sorted(set(a) | set(x for _, x in queries))
m = len(xs)
tree = [0] * (m + 1)
present = [False] * m


def add(i, v):
    i += 1
    while i <= m:
        tree[i] += v
        i += i & -i


def prefix(i):
    s = 0
    while i > 0:
        s += tree[i]
        i -= i & -i
    return s


LOG = 1
while (1 << LOG) <= m:
    LOG += 1


def kth(k):
    # k 番目（1 始まり）の値の、圧縮後の添字
    pos = 0
    for b in range(LOG - 1, -1, -1):
        nxt = pos + (1 << b)
        if nxt <= m and tree[nxt] < k:
            pos = nxt
            k -= tree[nxt]
    return pos


total = 0
for x in a:
    i = bisect_left(xs, x)
    if not present[i]:
        present[i] = True
        add(i, 1)
        total += 1

out = []
for t, x in queries:
    i = bisect_left(xs, x)
    if t == 0:
        if not present[i]:
            present[i] = True
            add(i, 1)
            total += 1
    elif t == 1:
        if present[i]:
            present[i] = False
            add(i, -1)
            total -= 1
    elif t == 2:
        # x は値ではなく順位（1 始まり）
        out.append(-1 if x > total else xs[kth(x)])
    elif t == 3:
        out.append(prefix(i + 1))
    elif t == 4:
        c = prefix(i + 1)
        out.append(-1 if c == 0 else xs[kth(c)])
    else:
        c = prefix(i)
        out.append(-1 if c == total else xs[kth(c + 1)])
print("\n".join(map(str, out)))
