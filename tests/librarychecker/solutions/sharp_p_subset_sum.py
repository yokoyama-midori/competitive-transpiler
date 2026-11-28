# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sharp_p_subset_sum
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



def poly_log(f, n):
    # f[0] = 1 のとき、log f の先頭 n 項。log f = ∫ f' / f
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
    # f[0] = 0 のとき、exp f の先頭 n 項（ニュートン法: g <- g * (1 - log g + f)）
    g = [1]
    m = 1
    while m < n:
        m *= 2
        lg = poly_log(g, m)
        h = [((f[i] if i < len(f) else 0) - lg[i]) % MOD for i in range(m)]
        h[0] = (h[0] + 1) % MOD
        g = convolve(g, h)[:m]
    return g[:n]



n, t = map(int, input().split())
s = list(map(int, input().split()))
count = [0] * (t + 1)
for x in s:
    if x <= t:
        count[x] += 1
length = t + 1
inv = [0, 1] + [0] * max(0, length)
for i in range(2, length + 1):
    inv[i] = (MOD - MOD // i) * inv[MOD % i] % MOD
# prod (1 + x^s) = exp(sum_s count_s * sum_k (-1)^(k+1) x^(s k) / k)
f = [0] * length
for x in range(1, t + 1):
    c = count[x]
    if c == 0:
        continue
    k = 1
    while x * k <= t:
        term = c * inv[k] % MOD
        if k % 2 == 1:
            f[x * k] = (f[x * k] + term) % MOD
        else:
            f[x * k] = (f[x * k] - term) % MOD
        k += 1
g = poly_exp(f, length)
print(*g[1:])
