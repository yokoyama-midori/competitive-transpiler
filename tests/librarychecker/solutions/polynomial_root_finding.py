# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/polynomial_root_finding
import random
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


def multiply(a, b):
    if min(len(a), len(b)) <= 16:
        res = [0] * (len(a) + len(b) - 1)
        for i, x in enumerate(a):
            if x == 0:
                continue
            for j, y in enumerate(b):
                res[i + j] = (res[i + j] + x * y) % MOD
        return res
    return convolve(a, b)


def trim(a):
    a = a[:]
    while len(a) > 1 and a[-1] == 0:
        a.pop()
    return a


def poly_divmod(f, g):
    # f = q * g + r（g の最高次の係数は 0 でない）。(q, r) を返す。r は、m - 1 個以下の係数
    f = trim(f)
    g = trim(g)
    n = len(f)
    m = len(g)
    if n < m:
        return [0], f
    k = n - m + 1
    if min(k, m) <= 32:
        q = [0] * k
        r = f[:]
        inv_lead = pow(g[-1], MOD - 2, MOD)
        for i in range(k - 1, -1, -1):
            c = r[i + m - 1] * inv_lead % MOD
            q[i] = c
            if c:
                for j in range(m):
                    r[i + j] = (r[i + j] - c * g[j]) % MOD
        return q, r[:max(1, m - 1)]
    rf = f[::-1][:k]
    rg = g[::-1][:k]
    rg = rg + [0] * (k - len(rg))
    iq = poly_inv(rg, k)
    q = multiply(rf, iq)[:k][::-1]
    prod = multiply(q, g)
    r = [(f[i] - prod[i]) % MOD for i in range(m - 1)]
    return q, (r if r else [0])



def monic(a):
    a = trim(a)
    inv = pow(a[-1], MOD - 2, MOD)
    return [x * inv % MOD for x in a]


def poly_gcd(a, b):
    a = trim(a)
    b = trim(b)
    while not (len(b) == 1 and b[0] == 0):
        a, b = b, trim(poly_divmod(a, b)[1])
    return monic(a)


def mul_mod(a, b, f):
    return poly_divmod(multiply(a, b), f)[1]


def pow_mod(base, e, f):
    # base^e mod f
    result = [1]
    base = poly_divmod(base, f)[1]
    while e > 0:
        if e & 1:
            result = mul_mod(result, base, f)
        e >>= 1
        if e > 0:
            base = mul_mod(base, base, f)
    return result


def sub_one(a):
    a = a[:]
    a[0] = (a[0] - 1) % MOD
    return a


def find_roots(g, roots):
    # g は、相異なる 1 次式の積（モニック）
    g = trim(g)
    deg = len(g) - 1
    if deg == 0:
        return
    if deg == 1:
        roots.append((-g[0]) % MOD)
        return
    while True:
        a = random.randint(0, MOD - 1)
        # (x + a)^((MOD - 1) / 2) - 1 と g の最大公約式で、2 つに分ける
        h = pow_mod([a, 1], (MOD - 1) // 2, g)
        t = poly_gcd(sub_one(h), g)
        if 1 <= len(t) - 1 < deg:
            other = poly_divmod(g, t)[0]
            find_roots(t, roots)
            find_roots(other, roots)
            return


n = int(input())
f = list(map(int, input().split()))
roots = []
if n >= 1:
    # x^MOD mod f から x を引き、f との最大公約式を取ると、f の、相異なる根を持つ 1 次因子の積になる
    xp = pow_mod([0, 1], MOD, f)
    h = xp + [0] * max(0, 2 - len(xp))
    h[1] = (h[1] - 1) % MOD
    g = poly_gcd(h, f)
    if len(trim(g)) > 1:
        find_roots(g, roots)
print(len(roots))
print(*roots)
