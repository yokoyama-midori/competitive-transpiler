# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/montmort_number_mod
import sys

input = sys.stdin.readline


n, m = map(int, input().split())
# a_k = (k - 1) * (a_(k-1) + a_(k-2))、a_0 = 1、a_1 = 0
a = [1 % m, 0]
for k in range(2, n + 1):
    a.append((k - 1) * (a[k - 1] + a[k - 2]) % m)
print(*a[1:])
