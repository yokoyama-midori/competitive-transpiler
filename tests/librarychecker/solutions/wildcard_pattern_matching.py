# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/wildcard_pattern_matching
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



s = input().strip()
t = input().strip()
n = len(s)
m = len(t)


def values(text):
    # 文字は 1..26、ワイルドカードは 0。出現の有無（0 / 1）も返す
    x = [0 if ch == "*" else ord(ch) - 96 for ch in text]
    p = [0 if v == 0 else 1 for v in x]
    return x, p


xs, ps = values(s)
xt, pt = values(t)
xt.reverse()
pt.reverse()
# 一致しないところの数は、sum p_s p_t (x_s - x_t)^2 = sum p_s x_s^2 * p_t + p_s * p_t x_t^2 - 2 * p_s x_s * p_t x_t
a1 = convolve([ps[i] * xs[i] * xs[i] for i in range(n)], pt)
a2 = convolve(ps, [pt[i] * xt[i] * xt[i] for i in range(m)])
a3 = convolve([ps[i] * xs[i] for i in range(n)], [pt[i] * xt[i] for i in range(m)])
res = []
for i in range(n - m + 1):
    j = i + m - 1
    mismatch = (a1[j] + a2[j] - 2 * a3[j]) % MOD
    res.append("1" if mismatch == 0 else "0")
print("".join(res))
