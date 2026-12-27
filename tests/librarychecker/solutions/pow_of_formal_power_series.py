# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/pow_of_formal_power_series
# Transpiler option: --bigint
import sys

input = sys.stdin.readline

MOD = 998244353


# Table of NTT twiddle factors (built once per stage)
roots_forward = [[] for _ in range(26)]
roots_inverse = [[] for _ in range(26)]


def get_roots(level, invert):
    table = roots_inverse[level] if invert else roots_forward[level]
    if len(table) == 0:
        length = 1 << level
        w = pow(3, (MOD - 1) // length, MOD)
        if invert:
            w = pow(w, MOD - 2, MOD)
        half = length // 2
        table = [1] * half
        for k in range(1, half):
            table[k] = table[k - 1] * w % MOD
        if invert:
            roots_inverse[level] = table
        else:
            roots_forward[level] = table
    return table


def ntt(a, invert):
    n = len(a)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    length = 2
    level = 1
    while length <= n:
        ws = get_roots(level, invert)
        half = length // 2
        for i in range(0, n, length):
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * ws[k] % MOD
                x = u + v
                if x >= MOD:
                    x -= MOD
                y = u - v
                if y < 0:
                    y += MOD
                a[i + k] = x
                a[i + k + half] = y
        length *= 2
        level += 1
    if invert:
        inv_n = pow(n, MOD - 2, MOD)
        for i in range(n):
            a[i] = a[i] * inv_n % MOD


def convolve(a, b):
    need = len(a) + len(b) - 1
    size = 1
    while size < need:
        size *= 2
    fa = a + [0] * (size - len(a))
    fb = b + [0] * (size - len(b))
    ntt(fa, False)
    ntt(fb, False)
    for i in range(size):
        fa[i] = fa[i] * fb[i] % MOD
    ntt(fa, True)
    return fa[:need]


def poly_inv(f, n):
    # g such that f * g ≡ 1 (mod x^n)
    return inv_extend(f, [pow(f[0], MOD - 2, MOD)], n)


def inv_extend(f, g, n):
    # When g is the inverse of f modulo x^len(g) (len(g) is a power of two),
    # continue with Newton method up to modulo x^n.
    # Use only cyclic convolution of length m
    g = g[:]
    while len(g) < n:
        half = len(g)
        m = half * 2
        fm = f[:m] + [0] * (m - len(f[:m]))
        ntt(fm, False)
        gm = g + [0] * (m - half)
        ntt(gm, False)
        e = [fm[i] * gm[i] % MOD for i in range(m)]
        ntt(e, True)
        # The lower half of f * g is known to be 1, 0, 0, ..., so zero out the
        # cyclically mixed part as a whole
        for i in range(half):
            e[i] = 0
        ntt(e, False)
        for i in range(m):
            e[i] = e[i] * gm[i] % MOD
        ntt(e, True)
        g = g + [(MOD - e[i]) % MOD for i in range(half, m)]
    return g[:n]


def poly_log(f, n):
    # When f[0] = 1, the first n terms of log f. log f = ∫ f' / f
    f = f[:n] + [0] * (n - len(f[:n]))
    df = [f[i] * i % MOD for i in range(1, n)] + [0]
    q = convolve(df, poly_inv(f, n))[:n]
    inv = [0, 1] + [0] * max(0, n - 1)
    for i in range(2, n + 1):
        inv[i] = (MOD - MOD // i) * inv[MOD % i] % MOD
    res = [0] * n
    for i in range(1, n):
        res[i] = q[i - 1] * inv[i] % MOD
    return res


def poly_exp(f, n):
    # When f[0] = 0, the first n terms of exp f.
    # g <- g * (1 + f - log g). The lower half of log g = ∫ g' / g is known to
    # equal f, so cyclic convolution suffices.
    size = 1
    while size < n:
        size *= 2
    f = f + [0] * (size - len(f))
    inv_int = [0, 1] + [0] * size
    for i in range(2, size + 1):
        inv_int[i] = (MOD - MOD // i) * inv_int[MOD % i] % MOD
    g = [1]
    w = [1]
    m = 1
    while m < size:
        big = m * 2
        # w is the inverse of g modulo x^m. Extend it first to m terms, then to
        # big terms for g' / g.
        w = inv_extend(g, w, m)
        w2 = inv_extend(g, w, big)
        dg = [g[i] * i % MOD for i in range(1, m)] + [0] * (big - m + 1)
        ntt(dg, False)
        ntt(w2, False)
        for i in range(big):
            dg[i] = dg[i] * w2[i] % MOD
        ntt(dg, True)
        # dg[k] (m - 1 <= k < big - 1) is the k-th coefficient of g' / g. The
        # i-th term of log g is its (i-1)-th term divided by i.
        u = [0] * m + [(f[i] - dg[i - 1] * inv_int[i]) % MOD for i in range(m, big)]
        ntt(u, False)
        gg = g + [0] * (big - m)
        ntt(gg, False)
        for i in range(big):
            u[i] = u[i] * gg[i] % MOD
        ntt(u, True)
        g = g + u[m:big]
        m = big
    return g[:n]


n, m = map(int, input().split())
a = list(map(int, input().split()))
if m == 0:
    print(*([1] + [0] * (n - 1)))
else:
    # Let k be the number of leading zeros. If f = x^k * g (g has nonzero
    # constant term), then f^m = x^(k*m) * g^m.
    k = 0
    while k < n and a[k] == 0:
        k += 1
    if k == n or k * m >= n:
        print(*([0] * n))
    else:
        length = n - k * m
        g = a[k:k + length]
        g0 = g[0]
        inv_g0 = pow(g0, MOD - 2, MOD)
        h = [x * inv_g0 % MOD for x in g]
        # g^m = g0^m * exp(m * log(h)). Reduce m modulo MOD - 1 as an exponent
        # and modulo MOD as a coefficient.
        lg = poly_log(h, length)
        scaled = [x * (m % MOD) % MOD for x in lg]
        e = poly_exp(scaled, length)
        coef = pow(g0, m % (MOD - 1), MOD)
        res = [0] * (k * m) + [x * coef % MOD for x in e]
        print(*res)
