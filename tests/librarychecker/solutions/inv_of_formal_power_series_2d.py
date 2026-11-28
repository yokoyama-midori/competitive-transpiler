# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/inv_of_formal_power_series_2d
import sys

MOD = 998244353
G = 3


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
        w = pow(G, (MOD - 1) // length, MOD)
        if invert:
            w = pow(w, MOD - 2, MOD)
        half = length >> 1
        ws = [1] * half
        for k in range(1, half):
            ws[k] = ws[k - 1] * w % MOD
        for i in range(0, n, length):
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * ws[k] % MOD
                a[i + k] = (u + v) % MOD
                a[i + k + half] = (u - v) % MOD
        length <<= 1
    if invert:
        inv_n = pow(n, MOD - 2, MOD)
        for i in range(n):
            a[i] = a[i] * inv_n % MOD


def convolve(a, b):
    need = len(a) + len(b) - 1
    size = 1
    while size < need:
        size <<= 1
    fa = a + [0] * (size - len(a))
    fb = b + [0] * (size - len(b))
    ntt(fa, False)
    ntt(fb, False)
    for i in range(size):
        fa[i] = fa[i] * fb[i] % MOD
    ntt(fa, True)
    return fa[:need]


def inverse_series(a, n):
    # 1 変数の形式的冪級数の逆元（先頭 n 項）
    b = [pow(a[0], MOD - 2, MOD)]
    k = 1
    while k < n:
        k2 = 2 * k
        ak = a[:k2] + [0] * (k2 - len(a[:k2]))
        ab = convolve(ak, b)[:k2]
        # b (2 - a b) = b - b (a b - 1)
        ab[0] = (ab[0] - 1) % MOD
        t = convolve(b, ab)[:k2]
        nb = b + [0] * (k2 - len(b))
        for i in range(k2):
            nb[i] = (nb[i] - t[i]) % MOD
        b = nb
        k = k2
    return b[:n]


data = sys.stdin.buffer.read().split()
n = int(data[0])
m = int(data[1])
# rows[j] は、y^j の係数（x の冪級数、長さ n）
rows = [[0] * n for _ in range(m)]
for i in range(n):
    for j in range(m):
        rows[j][i] = int(data[2 + i * m + j])

stride = 2 * n - 1


def mul_rows(a_rows, b_rows, out_rows):
    # 2 変数の積。x は n 未満に切り、y は out_rows 未満に切る（クロネッカー置換 x^i y^j -> t^(i + stride * j)）
    ka = min(len(a_rows), out_rows)
    kb = min(len(b_rows), out_rows)
    fa = [0] * (stride * ka)
    for j in range(ka):
        row = a_rows[j]
        base = stride * j
        for i in range(n):
            fa[base + i] = row[i]
    fb = [0] * (stride * kb)
    for j in range(kb):
        row = b_rows[j]
        base = stride * j
        for i in range(n):
            fb[base + i] = row[i]
    prod = convolve(fa, fb)
    res = []
    for j in range(out_rows):
        base = stride * j
        row = [0] * n
        if base < len(prod):
            for i in range(n):
                if base + i < len(prod):
                    row[i] = prod[base + i]
        res.append(row)
    return res


g = [inverse_series(rows[0], n)]
k = 1
while k < m:
    k2 = min(2 * k, m)
    h = mul_rows(rows[:k2], g, k2)
    h[0][0] = (h[0][0] - 1) % MOD
    # h の最初の k 行は 0。g_new の k 行目以降は、-(g * h) の k 行目以降
    shifted = h[k:k2]
    t = mul_rows(g, shifted, k2 - k)
    for j in range(k2 - k):
        g.append([(MOD - v) % MOD for v in t[j]])
    k = k2

out = []
for i in range(n):
    out.append(" ".join(str(g[j][i]) for j in range(m)))
print("\n".join(out))
