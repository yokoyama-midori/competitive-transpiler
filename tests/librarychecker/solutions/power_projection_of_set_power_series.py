# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/power_projection_of_set_power_series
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
n = int(data[0])
m_len = int(data[1])
a = [int(data[2 + i]) for i in range(1 << n)]
w = [int(data[2 + (1 << n) + i]) for i in range(1 << n)]
b0 = a[0]
t = a[:]
t[0] = 0
# u_k = <w, t^k>（k = 0 .. n）を、合成の手順の転置で求める
w_list = [w]  # レベル n: j = 0 のみ
for m in range(n - 1, -1, -1):
    size = 1 << m
    full = size - 1
    t1 = t[size: 2 * size]
    hat = ranked_zeta(t1, m)
    new_w = []
    for j in range(n - m + 1):
        cur = [0] * size
        if j < len(w_list):
            for s in range(size):
                cur[s] = w_list[j][s]
        if j >= 1:
            wu = w_list[j - 1][size: 2 * size]
            comp_w = [wu[full ^ s] for s in range(size)]
            conv = subset_convolve_hat(hat, comp_w, m)
            for s in range(size):
                v = cur[s] + conv[full ^ s]
                if v >= MOD:
                    v -= MOD
                cur[s] = v
        new_w.append(cur)
    w_list = new_w
fact = [1] * (m_len + n + 2)
for i in range(1, len(fact)):
    fact[i] = fact[i - 1] * i % MOD
u = [w_list[j][0] * fact[j] % MOD for j in range(n + 1)]
# ans_m = Σ_k C(m, k) b0^(m - k) u_k
inv_fact = [1] * len(fact)
inv_fact[len(fact) - 1] = pow(fact[len(fact) - 1], MOD - 2, MOD)
for i in range(len(fact) - 1, 0, -1):
    inv_fact[i - 1] = inv_fact[i] * i % MOD
bp = [1] * (m_len + 1)
for i in range(1, m_len + 1):
    bp[i] = bp[i - 1] * b0 % MOD
out = []
for mm in range(m_len):
    acc = 0
    for k in range(min(n, mm) + 1):
        acc = (acc + fact[mm] * inv_fact[k] % MOD * inv_fact[mm - k] % MOD * bp[mm - k] % MOD * u[k]) % MOD
    out.append(acc)
print(*out)
