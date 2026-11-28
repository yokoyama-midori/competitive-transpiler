# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/many_factorials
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


B = 1 << 15  # B * B が、MOD より大きい
LIM = B + 5
fact = [1] * (LIM + 1)
for i in range(1, LIM + 1):
    fact[i] = fact[i - 1] * i % MOD
ifact = [1] * (LIM + 1)
ifact[LIM] = pow(fact[LIM], MOD - 2, MOD)
for i in range(LIM, 0, -1):
    ifact[i - 1] = ifact[i] * i % MOD


def shift(f, a):
    # d 次多項式 f の、x = 0..d での値 f から、x = a..a+d での値を求める
    d = len(f) - 1
    h = [0] * (d + 1)
    for j in range(d + 1):
        v = f[j] * ifact[j] % MOD * ifact[d - j] % MOD
        if (d - j) % 2 == 1:
            v = (MOD - v) % MOD
        h[j] = v
    # u[t] = a - d + t（t = 0..2d）。その逆数と、連続する d+1 個の積を求める
    cnt = 2 * d + 1
    u = [(a - d + t) % MOD for t in range(cnt)]
    pref = [1] * (cnt + 1)
    for t in range(cnt):
        pref[t + 1] = pref[t] * u[t] % MOD
    ipref = [1] * (cnt + 1)
    ipref[cnt] = pow(pref[cnt], MOD - 2, MOD)
    for t in range(cnt, 0, -1):
        ipref[t - 1] = ipref[t] * u[t - 1] % MOD
    c = [0] * cnt
    for t in range(cnt):
        c[t] = ipref[t + 1] * pref[t] % MOD
    prod = convolve(h, c)
    res = [0] * (d + 1)
    for i in range(d + 1):
        window = pref[i + d + 1] * ipref[i] % MOD
        res[i] = prod[i + d] * window % MOD
    return res


# g(k) = Π_{i=1..B} (B k + i) を、k = 0..B で求める（点の数を倍にしていく）
inv_b = pow(B, MOD - 2, MOD)
f = [1, B + 1]
d = 1
while d < B:
    a1 = shift(f, d + 1)
    inv = d * inv_b % MOD
    a2 = shift(f, inv)
    a3 = shift(f, (inv + d + 1) % MOD)
    nf = [0] * (2 * d + 1)
    for x in range(2 * d + 1):
        left = f[x] if x <= d else a1[x - d - 1]
        right = a2[x] if x <= d else a3[x - d - 1]
        nf[x] = left * right % MOD
    f = nf
    d *= 2

# 先頭からの積: block[k] = g(0) g(1) ... g(k-1)
block = [1] * (B + 1)
for k in range(B):
    block[k + 1] = block[k] * f[k] % MOD

data = sys.stdin.read().split()
t = int(data[0])
queries = [int(data[1 + qi]) for qi in range(t)]
order = sorted(range(t), key=lambda qi: queries[qi])
answers = [0] * t
cur_block = -1
cur_pos = 0  # 現在の積は、cur_pos! に等しい（cur_block のブロックの中）
cur_prod = 1
for qi in order:
    n = queries[qi]
    k = n // B
    if k != cur_block:
        cur_block = k
        cur_pos = k * B
        cur_prod = block[k]
    while cur_pos < n:
        cur_pos += 1
        cur_prod = cur_prod * cur_pos % MOD
    answers[qi] = cur_prod
print("\n".join(map(str, answers)))
