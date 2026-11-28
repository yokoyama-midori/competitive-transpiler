# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/rectangle_sum
import sys
from bisect import bisect_left

input = sys.stdin.readline

n, q = map(int, input().split())
points = []
for _ in range(n):
    x, y, w = map(int, input().split())
    points.append((x, y, w))
points.sort()
ys = sorted(set(y for _, y, _ in points))
k = len(ys)

# 各クエリを、「x < X かつ y < Y の重みの和」の 4 回の問い合わせに分ける
events = []
for i in range(q):
    l, d, r, u = map(int, input().split())
    events.append((r, u, i, 1))
    events.append((l, u, i, -1))
    events.append((r, d, i, -1))
    events.append((l, d, i, 1))
events.sort()

tree = [0] * (k + 1)


def add(i, w):
    i += 1
    while i <= k:
        tree[i] += w
        i += i & -i


def prefix(i):
    s = 0
    while i > 0:
        s += tree[i]
        i -= i & -i
    return s


ans = [0] * q
j = 0
for x, y, i, sign in events:
    while j < n and points[j][0] < x:
        add(bisect_left(ys, points[j][1]), points[j][2])
        j += 1
    ans[i] += sign * prefix(bisect_left(ys, y))
print("\n".join(map(str, ans)))
