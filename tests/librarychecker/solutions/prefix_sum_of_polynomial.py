# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/prefix_sum_of_polynomial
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
                x = u + v
                if x >= MOD:
                    x -= MOD
                y = u - v
                if y < 0:
                    y += MOD
                a[i + k] = x
                a[i + k + half] = y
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



n = int(input())
a = list(map(int, input().split()))
# g(n) = Σ_i a_i Σ_{k<n} k^i。Σ_{k<n} e^{kt} = (e^{nt} - 1)/t * H(t)（H(t) = t / (e^t - 1) はベルヌーイ数の母関数）を使う
# g_j = (1/j!) Σ_{d >= 0} (a_{j-1+d} (j-1+d)!) * (H_d / ...)。c_i = a_i i!、h_d = [t^d] H(t) として、g_j = (1/j!) Σ_d c_{j-1+d} h_d
fact = [1] * (n + 2)
for i in range(1, n + 2):
    fact[i] = fact[i - 1] * i % MOD
inv_fact = [1] * (n + 2)
inv_fact[n + 1] = pow(fact[n + 1], MOD - 2, MOD)
for i in range(n + 1, 0, -1):
    inv_fact[i - 1] = inv_fact[i] * i % MOD
# (e^t - 1) / t = Σ t^k / (k + 1)!
e_series = [inv_fact[k + 1] for k in range(n)]
h = poly_inv(e_series, n)
c_rev = [a[n - 1 - k] * fact[n - 1 - k] % MOD for k in range(n)]
corr = convolve(c_rev, h)
g = [0] * (n + 1)
for j in range(1, n + 1):
    g[j] = corr[n - j] * inv_fact[j] % MOD
print(*g)
