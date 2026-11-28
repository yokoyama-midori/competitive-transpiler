# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/inv_of_formal_power_series_sparse
import sys

input = sys.stdin.readline


MOD = 998244353

n, k = map(int, input().split())
terms = []
for _ in range(k):
    i, a = map(int, input().split())
    terms.append((i, a))

a0 = 0
rest = []
for i, a in terms:
    if i == 0:
        a0 = a
    else:
        rest.append((i, a))
inv_a0 = pow(a0, MOD - 2, MOD)
b = [0] * n
b[0] = inv_a0
for i in range(1, n):
    s = 0
    for j, a in rest:
        if j > i:
            break
        s += a * b[i - j] % MOD
    b[i] = (MOD - s % MOD) % MOD * inv_a0 % MOD
print(*b)
