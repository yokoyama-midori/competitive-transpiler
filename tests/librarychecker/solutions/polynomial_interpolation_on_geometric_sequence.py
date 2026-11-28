# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/polynomial_interpolation_on_geometric_sequence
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
                x = u + v
                if x >= MOD:
                    x -= MOD
                y = u - v
                if y < 0:
                    y += MOD
                a[i + k] = x
                a[i + k + half] = y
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



def mod_inv(x):
    return pow(x, MOD - 2, MOD)


n, a, r = map(int, input().split())
ys = list(map(int, input().split())) if n > 0 else []
if n == 0:
    print()
elif n == 1:
    print(ys[0])
elif n == 2:
    x0 = a % MOD
    x1 = a * r % MOD
    c1 = (ys[1] - ys[0]) % MOD * mod_inv((x1 - x0) % MOD) % MOD
    c0 = (ys[0] - c1 * x0) % MOD
    print(c0, c1)
else:
    r_inv = mod_inv(r)
    # r^k と、r^(k(k-1)/2)（k は 0 から 2n まで）
    rp = [1] * (2 * n + 2)
    for k in range(1, 2 * n + 2):
        rp[k] = rp[k - 1] * r % MOD
    tri = [1] * (2 * n + 2)  # tri[k] = r^(k(k-1)/2)
    for k in range(1, 2 * n + 2):
        tri[k] = tri[k - 1] * rp[k - 1] % MOD
    inv_tri = [1] * (2 * n + 2)
    inv_r_pow = 1
    for k in range(1, 2 * n + 2):
        inv_tri[k] = inv_tri[k - 1] * inv_r_pow % MOD
        inv_r_pow = inv_r_pow * r_inv % MOD
    # w_s = Π_{k=1..s} (1 - r^k)、u_s = Π (r^k - 1) = (-1)^s w_s
    w = [1] * (n + 1)
    for s in range(1, n + 1):
        w[s] = w[s - 1] * ((1 - rp[s]) % MOD) % MOD
    inv_w = [1] * (n + 1)
    inv_w[n - 1] = mod_inv(w[n - 1])
    for s in range(n - 1, 0, -1):
        inv_w[s - 1] = inv_w[s] * ((1 - rp[s]) % MOD) % MOD
    # P(x) = Π (x - a r^j) の係数 p_k = (-a)^(n-k) r^C(n-k, 2) [n choose k]_r
    num = [1] * (n + 1)
    for m in range(1, n + 1):
        num[m] = num[m - 1] * ((1 - rp[n - m + 1]) % MOD) % MOD
    neg_a = (-a) % MOD
    neg_a_pow = [1] * (n + 1)
    for k in range(1, n + 1):
        neg_a_pow[k] = neg_a_pow[k - 1] * neg_a % MOD
    p = [0] * (n + 1)
    for k in range(0, n + 1):
        m = n - k  # [n choose m] = [n choose k]
        if m == 0 or m == n:
            qb = 1
        else:
            qb = num[m] * inv_w[m] % MOD
        p[k] = neg_a_pow[n - k] * tri[n - k] % MOD * qb % MOD
    # d_i = P'(x_i) = a^(n-1) r^(C(i,2) + i j) u_i (-1)^j u_j（j = n-1-i）。u_s = (-1)^s w_s なので、符号は (-1)^i。
    # i j = C(n-1, 2) - C(i, 2) - C(j, 2) を使って、r の冪を、表から求める。重み y_i / d_i を作る
    inv_a_pow = mod_inv(pow(a, n - 1, MOD))
    weights = [0] * n
    for i in range(n):
        j = n - 1 - i
        val = inv_w[i] * inv_w[j] % MOD
        if i % 2 == 1:
            val = (MOD - val) % MOD
        # 1 / r^(C(i,2) + i j) = inv_tri[i] * r^(-i j)、r^(-i j) = inv_tri[n-1] * tri[i] * tri[j]
        inv_expo = inv_tri[i] * inv_tri[n - 1] % MOD * tri[i] % MOD * tri[j] % MOD
        weights[i] = ys[i] * inv_a_pow % MOD * inv_expo % MOD * val % MOD
    # W_t = Σ_i w_i x_i^t = a^t * F(r^t)、F(z) = Σ w_i z^i。F(r^t) をチャープ Z 変換で求める
    a_vals = [weights[i] * inv_tri[i] % MOD for i in range(n)]
    a_rev = a_vals[::-1]
    b_vals = [tri[k] for k in range(2 * n)]
    conv = convolve(a_rev, b_vals)
    big_w = [0] * n
    a_pow_t = 1
    for t in range(n):
        # Σ_i a_vals[i] * b[i + t] = conv[(n - 1) + t]
        val = conv[n - 1 + t] * inv_tri[t] % MOD
        big_w[t] = val * a_pow_t % MOD
        a_pow_t = a_pow_t * a % MOD
    # c_k = Σ_{t=0}^{n-1-k} p_{k+1+t} W_t
    p_rev = p[1:][::-1]  # p_rev[j] = p_{n - j}
    conv2 = convolve(p_rev, big_w)
    # Σ_t p_{k+1+t} W_t = Σ_t p_rev[n - 1 - k - t] W_t = conv2[n - 1 - k]
    res = [conv2[n - 1 - k] for k in range(n)]
    print(*res)
