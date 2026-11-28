# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sum_of_exponential_times_polynomial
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


r, d, n = map(int, input().split())
r %= MOD
if r == 0:
    # i = 0 の項だけ（0^0 = 1）
    print(1 if (d == 0 and n >= 1) else 0)
else:
    size = d + 2
    pw = power_table(d, size)
    # S[k] = sum_{i < k} r^i i^d（k = 0 .. d + 1）
    s = [0] * size
    rp = 1
    for k in range(1, size):
        s[k] = (s[k - 1] + rp * pw[k - 1]) % MOD
        rp = rp * r % MOD
    xn = n % MOD
    if r == 1:
        # S は、次数 d + 1 の多項式。節点 0 .. d + 1 で、ラグランジュ補間
        pts = size
        values = s
        prefix = [1] * (pts + 1)
        for i in range(pts):
            prefix[i + 1] = prefix[i] * ((xn - i) % MOD) % MOD
        suffix = [1] * (pts + 1)
        for i in range(pts - 1, -1, -1):
            suffix[i] = suffix[i + 1] * ((xn - i) % MOD) % MOD
        fact = [1] * (pts + 1)
        for i in range(1, pts + 1):
            fact[i] = fact[i - 1] * i % MOD
        inv_fact = [1] * (pts + 1)
        inv_fact[pts] = pow(fact[pts], MOD - 2, MOD)
        for i in range(pts, 0, -1):
            inv_fact[i - 1] = inv_fact[i] * i % MOD
        ans = 0
        for i in range(pts):
            term = values[i] * prefix[i] % MOD * suffix[i + 1] % MOD * inv_fact[i] % MOD * inv_fact[pts - 1 - i] % MOD
            if (pts - 1 - i) % 2 == 1:
                term = (MOD - term) % MOD
            ans = (ans + term) % MOD
        print(ans)
    else:
        # S(n) = r^n F(n) - F(0)、F は次数 d 以下の多項式。(d + 1) 階の差分が 0 になることから、F(0) を求める
        m = d + 1
        fact = [1] * (m + 1)
        for i in range(1, m + 1):
            fact[i] = fact[i - 1] * i % MOD
        inv_fact = [1] * (m + 1)
        inv_fact[m] = pow(fact[m], MOD - 2, MOD)
        for i in range(m, 0, -1):
            inv_fact[i - 1] = inv_fact[i] * i % MOD
        inv_r = pow(r, MOD - 2, MOD)
        # F(k) = (S(k) + c) / r^k。sum_k (-1)^(m - k) C(m, k) F(k) = 0 から c を解く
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
        # F(k)（k = 0 .. d）を求めて、F(n mod MOD) をラグランジュ補間で求める
        pts = d + 1
        f = [0] * pts
        ik = 1
        for k in range(pts):
            f[k] = (s[k] + c) * ik % MOD
            ik = ik * inv_r % MOD
        prefix = [1] * (pts + 1)
        for i in range(pts):
            prefix[i + 1] = prefix[i] * ((xn - i) % MOD) % MOD
        suffix = [1] * (pts + 1)
        for i in range(pts - 1, -1, -1):
            suffix[i] = suffix[i + 1] * ((xn - i) % MOD) % MOD
        ans = 0
        for i in range(pts):
            term = f[i] * prefix[i] % MOD * suffix[i + 1] % MOD * inv_fact[i] % MOD * inv_fact[pts - 1 - i] % MOD
            if (pts - 1 - i) % 2 == 1:
                term = (MOD - term) % MOD
            ans = (ans + term) % MOD
        rn = pow(r, n % (MOD - 1), MOD)
        print((rn * ans - c) % MOD)
