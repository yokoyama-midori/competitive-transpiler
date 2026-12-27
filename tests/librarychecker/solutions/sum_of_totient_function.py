# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sum_of_totient_function
# Transpiler option: --bigint
import sys

MOD = 998244353

n = int(sys.stdin.readline())

# For small values, compute Euler's totient function with a linear sieve and
# take prefix sums.
limit = max(1, int(round(n ** (2 / 3))) + 1)
if limit > n:
    limit = n
phi = list(range(limit + 1))
for i in range(2, limit + 1):
    if phi[i] == i:
        for j in range(i, limit + 1, i):
            phi[j] -= phi[j] // i
small = [0] * (limit + 1)
for i in range(1, limit + 1):
    small[i] = (small[i - 1] + phi[i]) % MOD

# For large values, solve Φ(x) = x(x+1)/2 - sum_{d >= 2} Φ(x // d) for x = n //
# i, from large i downward.
cache = {}
big = {}
steps = n // (limit + 1)
res = [0] * (steps + 2)
for i in range(steps, 0, -1):
    x = n // i
    total = x * (x + 1) // 2
    d = 2
    while d <= x:
        y = x // d
        d2 = x // y
        if y <= limit:
            val = small[y]
        else:
            val = res[n // y]
        total -= (d2 - d + 1) * val
        d = d2 + 1
    res[i] = total % MOD
if n <= limit:
    print(small[n])
else:
    print(res[1])
