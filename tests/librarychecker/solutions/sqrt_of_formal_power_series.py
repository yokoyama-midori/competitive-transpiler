# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sqrt_of_formal_power_series
import sys

input = sys.stdin.readline

MOD = 998244353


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
    while length <= n:
        w = pow(3, (MOD - 1) // length, MOD)
        if invert:
            w = pow(w, MOD - 2, MOD)
        half = length // 2
        ws = [1] * half
        for k in range(1, half):
            ws[k] = ws[k - 1] * w % MOD
        for i in range(0, n, length):
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * ws[k] % MOD
                a[i + k] = (u + v) % MOD
                a[i + k + half] = (u - v) % MOD
        length *= 2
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
    # f * g ≡ 1 (mod x^n) となる g（ニュートン法）
    g = [pow(f[0], MOD - 2, MOD)]
    m = 1
    while m < n:
        m *= 2
        h = f[:m] + [0] * (m - len(f[:m]))
        fg = convolve(h, g)[:m]
        fg = [(-x) % MOD for x in fg]
        fg[0] = (fg[0] + 2) % MOD
        g = convolve(g, fg)[:m]
    return g[:n]



def sqrt_mod(y, p):
    # Tonelli-Shanks 法。解がなければ -1
    y %= p
    if y == 0:
        return 0
    if p == 2:
        return y
    if pow(y, (p - 1) // 2, p) != 1:
        return -1
    q = p - 1
    s = 0
    while q % 2 == 0:
        q //= 2
        s += 1
    z = 2
    while pow(z, (p - 1) // 2, p) != p - 1:
        z += 1
    m = s
    c = pow(z, q, p)
    t = pow(y, q, p)
    r = pow(y, (q + 1) // 2, p)
    while t != 1:
        i = 0
        tt = t
        while tt != 1:
            tt = tt * tt % p
            i += 1
        b = c
        for _ in range(m - i - 1):
            b = b * b % p
        m = i
        c = b * b % p
        t = t * c % p
        r = r * b % p
    return r



n = int(input())
a = list(map(int, input().split()))
# 先頭の 0 の個数 k。f = x^k * h なら、k が奇数のとき、平方根はない
k = 0
while k < n and a[k] == 0:
    k += 1
if k == n:
    print(*([0] * n))
elif k % 2 == 1:
    print(-1)
else:
    half = k // 2
    length = n - half
    h = a[k:k + length]
    r0 = sqrt_mod(h[0], MOD)
    if r0 == -1:
        print(-1)
    else:
        # ニュートン法: g <- (g + h / g) / 2
        g = [r0]
        inv2 = (MOD + 1) // 2
        m = 1
        while m < length:
            m *= 2
            hh = h[:m] + [0] * (m - len(h[:m]))
            ig = poly_inv(g + [0] * (m - len(g)), m)
            t = convolve(hh, ig)[:m]
            gg = g + [0] * (m - len(g))
            g = [(gg[i] + t[i]) * inv2 % MOD for i in range(m)]
        print(*([0] * half + g[:length]))
