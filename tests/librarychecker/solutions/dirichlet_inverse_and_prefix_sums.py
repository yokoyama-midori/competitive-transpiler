# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/dirichlet_inverse_and_prefix_sums
import math
import sys

MOD = 998244353

# f（累積和 F が与えられる）のディリクレ逆元 g の累積和を求める。h = f * g が、δ（h(1) = 1、ほかは 0）になるように。
# 値の一覧: Q_N = { floor(N / x) } を、添字 0 .. n - 1 に並べる。添字 i <= t なら、値は i。そうでなければ、値は N // (n - i)。


def cube_root(x):
    r = int(round(x ** (1.0 / 3.0)))
    while r * r * r > x:
        r -= 1
    while (r + 1) * (r + 1) * (r + 1) <= x:
        r += 1
    return r


def inverse_prefix(n_max, F):
    sq = math.isqrt(n_max)
    t = sq if sq * sq + sq <= n_max else sq - 1
    n = t + sq + 1

    def get_index(d):
        if d <= t:
            return d
        return n - n_max // d

    def get_floor(i):
        if i <= t:
            return i
        return n_max // (n - i)

    # H は、δ の累積和（1 以上の全ての値で 1）
    H = [1] * n
    H[0] = 0
    if n_max == 1:
        return [0, H[1] * pow(F[1], MOD - 2, MOD) % MOD]
    c = pow(F[1], MOD - 2, MOD)
    F = [x * c % MOD for x in F]
    f = [0] * n
    h = [0] * n
    for i in range(1, n):
        f[i] = (F[i] - F[i - 1]) % MOD
        h[i] = (H[i] - H[i - 1]) % MOD
    g = [0] * n
    kk = cube_root(n_max)
    S = max(sq, kk * kk)
    g[1] = H[1]
    for i in range(2, n):
        a = get_floor(i)
        if a > S:
            break
        g[i] = (h[i] - g[1] * f[i]) % MOD
        if a * a <= S:
            j = get_index(a * a)
            h[j] = (h[j] - f[i] * g[i]) % MOD
        ub = min(i - 1, S // a)
        for b in range(2, ub + 1):
            j = get_index(a * b)
            h[j] = (h[j] - f[i] * g[b] - f[b] * g[i]) % MOD
    G = [0] * n
    acc = 0
    for i in range(n):
        acc = (acc + g[i]) % MOD
        G[i] = acc
    z = n_max // (S + 1)
    while z >= 1:
        m = n_max // z
        ub = math.isqrt(m)
        val = (H[n - z] - g[1] * F[n - z] + F[ub] * G[ub]) % MOD
        for a in range(2, ub + 1):
            idx = get_index(m // a)
            val = (val - f[a] * G[idx] - g[a] * F[idx]) % MOD
        G[n - z] = val
        z -= 1
    return [x * c % MOD for x in G]


data = sys.stdin.buffer.read().split()
t_cases = int(data[0])
pos = 1
out = []
for _ in range(t_cases):
    n_max = int(data[pos])
    pos += 1
    sq = math.isqrt(n_max)
    t = sq if sq * sq + sq <= n_max else sq - 1
    n = t + sq + 1
    F = [0] * n
    for i in range(1, n):
        F[i] = int(data[pos + i - 1])
    pos += n - 1
    result = inverse_prefix(n_max, F)
    out.append(" ".join(map(str, result[1:])))
print("\n".join(out))
