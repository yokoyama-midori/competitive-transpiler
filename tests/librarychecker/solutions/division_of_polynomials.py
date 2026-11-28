# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/division_of_polynomials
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



n, m = map(int, input().split())
f = list(map(int, input().split()))
g = list(map(int, input().split()))
if n < m:
    print(0, n)
    print()
    print(*f)
else:
    # q = reverse( reverse(f) * inverse(reverse(g)) ) の先頭 n - m + 1 項
    size = n - m + 1
    rf = f[::-1][:size]
    rg = g[::-1][:size]
    rg = rg + [0] * (size - len(rg))
    inv = poly_inv(rg, size)
    rq = convolve(rf, inv)[:size]
    q = rq[::-1]
    # r = f - q * g（次数が m 未満の部分）
    prod = convolve(q, g)
    r = [(f[i] - prod[i]) % MOD for i in range(m - 1)]
    while r and r[-1] == 0:
        r.pop()
    while q and q[-1] == 0:
        q.pop()
    print(len(q), len(r))
    print(*q)
    print(*r)
