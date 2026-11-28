# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/polynomial_composite_set_power_series
import sys

MOD = 998244353

LOG_MAX = 21
popcnt = [0] * (1 << 20)
for i in range(1, 1 << 20):
    popcnt[i] = popcnt[i >> 1] + (i & 1)


def ranked_zeta(a, m):
    # 階数ごとの、部分集合に対する和（ゼータ変換）。結果は、(m + 1) * 2^m の平らな配列
    size = 1 << m
    f = [0] * ((m + 1) * size)
    for s in range(size):
        f[popcnt[s] * size + s] = a[s]
    for r in range(m + 1):
        base = r * size
        bit = 1
        while bit < size:
            for s in range(size):
                if s & bit:
                    x = f[base + s] + f[base + (s ^ bit)]
                    if x >= MOD:
                        x -= MOD
                    f[base + s] = x
            bit <<= 1
    return f


def subset_convolve_hat(fa, b, m):
    # fa は、ranked_zeta(a, m)。a と b の、素な和集合による畳み込み（C[S] = Σ_{U ⊔ V = S} a[U] b[V]）
    size = 1 << m
    fb = ranked_zeta(b, m)
    g = [0] * ((m + 1) * size)
    for s in range(size):
        pc = popcnt[s]
        for r in range(m + 1):
            lo = r - pc
            if lo < 0:
                lo = 0
            hi = pc if pc < r else r
            acc = 0
            for i in range(lo, hi + 1):
                acc += fa[i * size + s] * fb[(r - i) * size + s] % MOD
            g[r * size + s] = acc % MOD
    for r in range(m + 1):
        base = r * size
        bit = 1
        while bit < size:
            for s in range(size):
                if s & bit:
                    x = g[base + s] - g[base + (s ^ bit)]
                    if x < 0:
                        x += MOD
                    g[base + s] = x
            bit <<= 1
    res = [0] * size
    for s in range(size):
        res[s] = g[popcnt[s] * size + s]
    return res


data = sys.stdin.buffer.read().split()
m_len = int(data[0])
n = int(data[1])
a = [int(data[2 + i]) for i in range(m_len)]
b = [int(data[2 + m_len + i]) for i in range(1 << n)]
b0 = b[0]
t = b[:]
t[0] = 0
# f(x + b0) の先頭 n + 1 項 h_k = Σ_i a_i C(i, k) b0^(i - k)
top = m_len + 1
fact = [1] * (top + 1)
for i in range(1, top + 1):
    fact[i] = fact[i - 1] * i % MOD
inv_fact = [1] * (top + 1)
inv_fact[top] = pow(fact[top], MOD - 2, MOD)
for i in range(top, 0, -1):
    inv_fact[i - 1] = inv_fact[i] * i % MOD
bp = [1] * (m_len + 1)
for i in range(1, m_len + 1):
    bp[i] = bp[i - 1] * b0 % MOD
# D[j] = f^(j)(t の先頭の変数だけ) 。最初は、定数項 j! h_j = f^(j)(b0)
d_list = []
for j in range(n + 1):
    # f^(j)(b0) = Σ_{i >= j} a_i i! / (i - j)! b0^(i - j)
    acc = 0
    for i in range(j, m_len):
        acc = (acc + a[i] * fact[i] % MOD * inv_fact[i - j] % MOD * bp[i - j]) % MOD
    d_list.append([acc])
for m in range(n):
    size = 1 << m
    t1 = t[size: 2 * size]
    hat = ranked_zeta(t1, m)
    new_d = []
    for j in range(n - m):
        upper = subset_convolve_hat(hat, d_list[j + 1], m)
        new_d.append(d_list[j] + upper)
    d_list = new_d
print(*d_list[0])
