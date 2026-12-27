# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/pow_of_formal_power_series_sparse
# Transpiler option: --bigint
import sys

input = sys.stdin.readline


MOD = 998244353

n, k, m = map(int, input().split())
terms = []
for _ in range(k):
    i, a = map(int, input().split())
    terms.append((i, a))

terms.sort()
if m == 0:
    print(*([1] + [0] * (n - 1)))
elif not terms:
    # When K = 0, f = 0. If m is positive, f^m = 0.
    print(*([0] * n))
else:
    # shift is the index of the leading coefficient. If f = x^shift * h (h has
    # nonzero constant term), then f^m = x^(shift * m) * h^m.
    shift = terms[0][0]
    if shift * m >= n:
        print(*([0] * n))
    else:
        length = n - shift * m
        h0 = terms[0][1]
        rest = [(i - shift, a) for i, a in terms[1:]]
        inv = [0, 1] + [0] * max(0, length - 1)
        for i in range(2, length + 1):
            inv[i] = (MOD - MOD // i) * inv[MOD % i] % MOD
        inv_h0 = pow(h0, MOD - 2, MOD)
        mm = m % MOD
        b = [0] * length
        b[0] = pow(h0, m % (MOD - 1), MOD)
        # When g = h^m, h g' = m h' g. b_i = (1 / (i h0)) sum_{j >= 1} (m j - (i
        # - j)) h_j b_(i-j)
        for i in range(1, length):
            s = 0
            for j, a in rest:
                if j > i:
                    break
                s += (mm * j - (i - j)) % MOD * a % MOD * b[i - j] % MOD
            b[i] = s % MOD * inv[i] % MOD * inv_h0 % MOD
        print(*([0] * (shift * m) + b))
