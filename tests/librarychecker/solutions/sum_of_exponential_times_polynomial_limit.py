# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sum_of_exponential_times_polynomial_limit
import sys

input = sys.stdin.readline


MOD = 998244353


def power_table(d, size):
    # i^d（i = 0 .. size - 1）を、線形篩で求める。0^0 = 1
    pw = [0] * size
    if size > 0:
        pw[0] = 1 if d == 0 else 0
    if size > 1:
        pw[1] = 1
    spf = [0] * size
    primes = []
    for i in range(2, size):
        if spf[i] == 0:
            spf[i] = i
            primes.append(i)
            pw[i] = pow(i, d, MOD)
        for p in primes:
            if p > spf[i] or i * p >= size:
                break
            spf[i * p] = p
            pw[i * p] = pw[i] * pw[p] % MOD
    return pw


r, d = map(int, input().split())
r %= MOD
if r == 0:
    print(1 if d == 0 else 0)
else:
    size = d + 2
    pw = power_table(d, size)
    s = [0] * size
    rp = 1
    for k in range(1, size):
        s[k] = (s[k - 1] + rp * pw[k - 1]) % MOD
        rp = rp * r % MOD
    m = d + 1
    fact = [1] * (m + 1)
    for i in range(1, m + 1):
        fact[i] = fact[i - 1] * i % MOD
    inv_fact = [1] * (m + 1)
    inv_fact[m] = pow(fact[m], MOD - 2, MOD)
    for i in range(m, 0, -1):
        inv_fact[i - 1] = inv_fact[i] * i % MOD
    inv_r = pow(r, MOD - 2, MOD)
    num = 0
    ik = 1
    for k in range(m + 1):
        coef = fact[m] * inv_fact[k] % MOD * inv_fact[m - k] % MOD * ik % MOD
        if (m - k) % 2 == 1:
            coef = (MOD - coef) % MOD
        num = (num + coef * s[k]) % MOD
        ik = ik * inv_r % MOD
    den = pow((inv_r - 1) % MOD, m, MOD)
    c = (MOD - num) % MOD * pow(den, MOD - 2, MOD) % MOD
    # |r| < 1 のとき r^n -> 0 なので、極限は -F(0) = -c
    print((MOD - c) % MOD)
