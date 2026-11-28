# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/static_range_frequency
import sys
from bisect import bisect_left

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))
positions = {}
for i, x in enumerate(a):
    if x not in positions:
        positions[x] = []
    positions[x].append(i)

out = []
for _ in range(q):
    l, r, x = map(int, input().split())
    if x not in positions:
        out.append(0)
    else:
        p = positions[x]
        out.append(bisect_left(p, r) - bisect_left(p, l))
print("\n".join(map(str, out)))
