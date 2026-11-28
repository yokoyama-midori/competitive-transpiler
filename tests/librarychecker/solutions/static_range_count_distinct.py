# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/static_range_count_distinct
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))
queries = [[] for _ in range(n + 1)]
for i in range(q):
    l, r = map(int, input().split())
    queries[r].append((l, i))

tree = [0] * (n + 1)


def add(i, x):
    i += 1
    while i <= n:
        tree[i] += x
        i += i & -i


def prefix(i):
    s = 0
    while i > 0:
        s += tree[i]
        i -= i & -i
    return s


last = {}
ans = [0] * q
for r in range(1, n + 1):
    x = a[r - 1]
    if x in last:
        add(last[x], -1)
    last[x] = r - 1
    add(r - 1, 1)
    for l, i in queries[r]:
        ans[i] = prefix(r) - prefix(l)
print("\n".join(map(str, ans)))
