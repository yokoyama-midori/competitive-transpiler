# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/polynomial_interpolation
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


def build(node, lo, hi, pts, tree):
    # tree[node] = prod_{j in [lo, hi)} (x - pts[j])
    if hi - lo == 1:
        tree[node] = [(-pts[lo]) % MOD, 1]
        return
    mid = (lo + hi) // 2
    build(2 * node, lo, mid, pts, tree)
    build(2 * node + 1, mid, hi, pts, tree)
    tree[node] = multiply(tree[2 * node], tree[2 * node + 1])


def evaluate(node, lo, hi, f, tree, res):
    # f は、tree[node] で割った余り
    if hi - lo == 1:
        res[lo] = f[0]
        return
    mid = (lo + hi) // 2
    evaluate(2 * node, lo, mid, poly_divmod(f, tree[2 * node])[1], tree, res)
    evaluate(2 * node + 1, mid, hi, poly_divmod(f, tree[2 * node + 1])[1], tree, res)


def multipoint(f, pts):
    m = len(pts)
    tree = [None] * (4 * m)
    build(1, 0, m, pts, tree)
    res = [0] * m
    evaluate(1, 0, m, poly_divmod(f, tree[1])[1], tree, res)
    return res, tree


def combine(node, lo, hi, weights, tree):
    # sum_i weights[i] * prod_{j != i} (x - pts[j]) を、区間 [lo, hi) の範囲で
    if hi - lo == 1:
        return [weights[lo]]
    mid = (lo + hi) // 2
    left = combine(2 * node, lo, mid, weights, tree)
    right = combine(2 * node + 1, mid, hi, weights, tree)
    a = multiply(left, tree[2 * node + 1])
    b = multiply(right, tree[2 * node])
    size = max(len(a), len(b))
    return [((a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0)) % MOD for i in range(size)]


def interpolate(pts, ys):
    n = len(pts)
    tree = [None] * (4 * n)
    build(1, 0, n, pts, tree)
    deriv = [tree[1][i] * i % MOD for i in range(1, len(tree[1]))]
    d_values = [0] * n
    evaluate(1, 0, n, poly_divmod(deriv, tree[1])[1], tree, d_values)
    weights = [ys[i] * pow(d_values[i], MOD - 2, MOD) % MOD for i in range(n)]
    result = combine(1, 0, n, weights, tree)
    return (result + [0] * n)[:n]



n = int(input())
xs = list(map(int, input().split()))
ys = list(map(int, input().split()))
print(*interpolate(xs, ys))
