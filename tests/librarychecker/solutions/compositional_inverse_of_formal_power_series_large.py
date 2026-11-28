# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/compositional_inverse_of_formal_power_series_large
import sys

sys.setrecursionlimit(10000)

MOD = 998244353

roots_fwd = [[] for _ in range(26)]
roots_inv = [[] for _ in range(26)]


def get_roots(level, invert):
    table = roots_inv[level] if invert else roots_fwd[level]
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
            roots_inv[level] = table
        else:
            roots_fwd[level] = table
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
    # a * b（長さ len(a) + len(b) - 1）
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


def middle_product(a, b):
    # c[i] = Σ_j b[j] a[i + j]（i = 0 .. len(a) - len(b)）
    size = 1
    while size < len(a):
        size *= 2
    fa = a + [0] * (size - len(a))
    fb = b[::-1] + [0] * (size - len(b))
    ntt(fa, False)
    ntt(fb, False)
    for i in range(size):
        fa[i] = fa[i] * fb[i] % MOD
    ntt(fa, True)
    # 巡回畳み込みだが、必要な範囲（len(b) - 1 以上、len(a) 未満）は、折り返しの影響を受けない
    return fa[len(b) - 1:len(a)]


def convolve_2d(f, g):
    # 2 変数の多項式の積（f[x][y]）。y の方向の幅を、積の幅にそろえて、1 列にして、畳み込む
    h1 = len(f)
    w1 = len(f[0])
    h2 = len(g)
    w2 = len(g[0])
    h = h1 + h2 - 1
    w = w1 + w2 - 1
    ff = [0] * (h1 * w)
    gg = [0] * (h2 * w)
    for x in range(h1):
        for y in range(w1):
            ff[w * x + y] = f[x][y]
    for x in range(h2):
        for y in range(w2):
            gg[w * x + y] = g[x][y]
    hh = convolve(ff, gg)
    result = []
    for x in range(h):
        result.append(hh[w * x: w * x + w])
    return result



def multiply_trunc(a, b, n):
    # a * b の先頭 n 項（a, b の長さは n 以下）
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
    res = fa[:n]
    if len(res) < n:
        res = res + [0] * (n - len(res))
    return res


def inverse_series(f, n):
    g = [pow(f[0], MOD - 2, MOD)]
    m = 1
    while m < n:
        m *= 2
        h = f[:m] + [0] * (m - len(f[:m]))
        fg = multiply_trunc(h, g, m)
        fg = [(-x) % MOD for x in fg]
        fg[0] = (fg[0] + 2) % MOD
        g = multiply_trunc(g, fg, m)
    return g[:n]



def integrate_series(f):
    return [0] + [f[i] * pow(i + 1, MOD - 2, MOD) % MOD for i in range(len(f))]


def series_log(f, n):
    # f[0] = 1 の、log f の先頭 n 項
    f = f[:n] + [0] * (n - len(f[:n]))
    derivative = [f[i] * i % MOD for i in range(1, n)]
    if len(derivative) == 0:
        return [0] * n
    quotient = multiply_trunc(derivative, inverse_series(f, n), n - 1)
    result = integrate_series(quotient)
    return result[:n]


def series_exp(f, n):
    # f[0] = 0 の、exp f の先頭 n 項（ニュートン法）
    g = [1]
    m = 1
    while m < n:
        m *= 2
        lg = series_log(g + [0] * (m - len(g)), m)
        h = [0] * m
        for i in range(m):
            fi = f[i] if i < len(f) else 0
            h[i] = (fi - lg[i]) % MOD
        h[0] = (h[0] + 1) % MOD
        g = multiply_trunc(g, h, m)
    return g[:n]


def series_pow_1(f, exponent, n):
    # f[0] = 1 の、f^exponent の先頭 n 項
    lg = series_log(f, n)
    return series_exp([x * exponent % MOD for x in lg], n)


def flatten_2d(f, width, size):
    arr = [0] * size
    for x in range(len(f)):
        row = f[x]
        base = width * x
        for y in range(len(row)):
            arr[base + y] = row[y]
    return arr


def power_coefficients(f, k, n):
    # [x^k] f(x)^i（i = 0 .. n）を、分母 1 - y f(x) の、Bostan-Mori 法で求める。len(f) == k + 1
    P = [[0, 0] for _ in range(k + 1)]
    Q = [[0, 0] for _ in range(k + 1)]
    P[0][0] = 1
    Q[0][0] = 1
    for i in range(len(f)):
        Q[i][1] = (MOD - f[i]) % MOD
    while k > 0:
        R = [row[:] for row in Q]
        for i in range(1, len(R), 2):
            R[i] = [(MOD - x) % MOD for x in R[i]]
        # P * R と、Q * R を、R の変換を共有して求める（P, Q, R は、同じ形）
        height = len(P)
        width = 2 * len(P[0]) - 1
        need = (2 * height - 1) * width
        size = 1
        while size < need:
            size *= 2
        fp = flatten_2d(P, width, size)
        fq = flatten_2d(Q, width, size)
        fr = flatten_2d(R, width, size)
        ntt(fp, False)
        ntt(fq, False)
        ntt(fr, False)
        for i in range(size):
            fp[i] = fp[i] * fr[i] % MOD
            fq[i] = fq[i] * fr[i] % MOD
        ntt(fp, True)
        ntt(fq, True)
        half = k // 2 + 1
        new_p = []
        new_q = []
        for i in range(half):
            row_p = 2 * i | (k & 1)
            row_q = 2 * i
            new_p.append(fp[width * row_p: width * row_p + min(width, n + 1)])
            new_q.append(fq[width * row_q: width * row_q + min(width, n + 1)])
        P = new_p
        Q = new_q
        k //= 2
    num = P[0][: n + 1] + [0] * (n + 1 - len(P[0][: n + 1]))
    den = Q[0][: n + 1] + [0] * (n + 1 - len(Q[0][: n + 1]))
    return multiply_trunc(num, inverse_series(den, n + 1), n + 1)


def compositional_inverse(f):
    # f[0] = 0、f[1] != 0。ラグランジュの反転公式: n [x^n] f(x)^i = [x^(n-i)] i (g(x) / x)^(-n)
    n = len(f) - 1
    if n == 0:
        return f[:]
    c = f[1]
    inv_c = pow(c, MOD - 2, MOD)
    f = [x * inv_c % MOD for x in f]
    a = power_coefficients(f, n, n)
    g = [0] * n
    for i in range(1, n + 1):
        g[n - i] = n * a[i] % MOD * pow(i, MOD - 2, MOD) % MOD
    g = series_pow_1(g, (MOD - pow(n, MOD - 2, MOD)) % MOD, n)
    g = [0] + g
    power = 1
    for i in range(len(g)):
        g[i] = g[i] * power % MOD
        power = power * inv_c % MOD
    return g


data = sys.stdin.buffer.read().split()
n = int(data[0])
f_in = [int(data[1 + i]) for i in range(n)]
print(*compositional_inverse(f_in))
