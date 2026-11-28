# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/static_range_sum
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))
acc = [0] * (n + 1)
for i in range(n):
    acc[i + 1] = acc[i] + a[i]
out = []
for _ in range(q):
    l, r = map(int, input().split())
    out.append(acc[r] - acc[l])
print("\n".join(map(str, out)))
