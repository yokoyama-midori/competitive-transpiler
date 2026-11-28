# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/exp_of_formal_power_series_sparse
import sys

input = sys.stdin.readline


MOD = 998244353

n, k = map(int, input().split())
terms = []
for _ in range(k):
    i, a = map(int, input().split())
    terms.append((i, a))

terms.sort()
inv = [0, 1] + [0] * max(0, n - 1)
for i in range(2, n + 1):
    inv[i] = (MOD - MOD // i) * inv[MOD % i] % MOD
# g = exp f のとき g' = f' g。b_i = (1 / i) sum_{j >= 1} j a_j b_(i-j)
b = [0] * n
b[0] = 1
rest = [(i, a) for i, a in terms if i > 0]
for i in range(1, n):
    s = 0
    for j, a in rest:
        if j > i:
            break
        s += j * a % MOD * b[i - j] % MOD
    b[i] = s % MOD * inv[i] % MOD
print(*b)
