# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/compositional_inverse_of_formal_power_series
import sys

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


def compose(f, g, n):
    # f(g(x)) の先頭 n 項。g[0] = 0（Brent–Kung 法）
    f = f[:n] + [0] * (n - len(f[:n]))
    g = g[:n] + [0] * (n - len(g[:n]))
    m = 1
    while m * m < n:
        m += 1
    # g^0 .. g^m
    powers = [[1] + [0] * (n - 1)]
    for i in range(1, m + 1):
        powers.append(multiply_trunc(powers[i - 1], g, n))
    blocks = (n + m - 1) // m
    # 各ブロックの Σ_i f[j m + i] g^i
    block_polys = []
    for j in range(blocks):
        acc = [0] * n
        for i in range(m):
            idx = j * m + i
            if idx >= n:
                break
            c = f[idx]
            if c == 0:
                continue
            gi = powers[i]
            for t in range(n):
                acc[t] = (acc[t] + c * gi[t]) % MOD
        block_polys.append(acc)
    # ホーナー法で、(g^m) の冪をかけていく
    size = 1
    while size < 2 * n:
        size *= 2
    gm_hat = powers[m] + [0] * (size - n)
    ntt(gm_hat, False)
    result = block_polys[blocks - 1]
    for j in range(blocks - 2, -1, -1):
        fr = result + [0] * (size - n)
        ntt(fr, False)
        for i in range(size):
            fr[i] = fr[i] * gm_hat[i] % MOD
        ntt(fr, True)
        nxt = block_polys[j]
        result = [(fr[t] + nxt[t]) % MOD for t in range(n)]
    return result


data = sys.stdin.buffer.read().split()
n = int(data[0])
a = [int(data[1 + i]) for i in range(n)]
# g をニュートン法で求める。f(g) = x。g を m 項から 2m 項へ
g = [0, pow(a[1], MOD - 2, MOD)]
m = 2
while m < n:
    m2 = min(2 * m, n)
    g = g + [0] * (m2 - len(g))
    f_cut = a[:m2] + [0] * (m2 - len(a[:m2]))
    fg = compose(f_cut, g, m2)
    fd = [(i + 1) * f_cut[i + 1] % MOD for i in range(m2 - 1)] + [0]
    fdg = compose(fd, g, m2)
    err = fg[:]
    err[1] = (err[1] - 1) % MOD
    delta = multiply_trunc(err, inverse_series(fdg, m2), m2)
    g = [(g[i] - delta[i]) % MOD for i in range(m2)]
    m = m2
print(*g[:n])
