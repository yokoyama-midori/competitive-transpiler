# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/consecutive_terms_of_linear_recurrent_sequence
import sys

MOD = 998244353

# NTT の回転因子の表（段ごとに、一度だけ作る）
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


data = sys.stdin.buffer.read().split()
d = int(data[0])
k = int(data[1])
m = int(data[2])
a = [int(data[3 + i]) for i in range(d)]
c = [int(data[3 + d + i]) for i in range(d)]
# a_i = sum_j c_j a_(i-j)。母関数は P(x) / Q(x)、Q(x) = 1 - sum c_j x^j
q = [1] + [(-x) % MOD for x in c]


def terms_from(b, count):
    # 先頭の d 項が b の数列の、先頭 count 項（b は a_k.. a_(k+d-1) など）
    pk = convolve(b, q)[:d]
    inv_q = poly_inv(q + [0] * max(0, count - len(q)), count)
    res = convolve(pk, inv_q)[:count]
    return res + [0] * (count - len(res))


if k < d:
    # 先頭の d 項が、そのまま使える
    out = terms_from(a, m + d)[k:k + m]
    print(*out)
    sys.exit()

if d == 1:
    ratio = c[0]
    cur = a[0] * pow(ratio, k, MOD) % MOD
    out = []
    for i in range(m):
        out.append(cur)
        cur = cur * ratio % MOD
    print(*out)
    sys.exit()

length = 2 * d + 1
inv_q = poly_inv(q + [0] * max(0, length - len(q)), length)
p = convolve(a, q)[:d]
ext = convolve(p, inv_q)[:length]
ext = ext + [0] * (length - len(ext))

# 特性多項式 C(x) = x^d - sum c_j x^(d - j)（モニック）。x^k mod C を、上位ビットから、2 乗と、x を掛けることで求める
char = [0] * (d + 1)
char[d] = 1
for j in range(1, d + 1):
    char[d - j] = (-c[j - 1]) % MOD
rev_char = char[::-1]
inv_rev = poly_inv(rev_char + [0] * max(0, d - len(rev_char)), d)

size = 1
while size < 2 * d:
    size *= 2
kk = d - 1  # 2 乗の結果（長さ 2d - 1）を C で割るときの、商の長さ
inv_rev_hat = inv_rev[:kk] + [0] * (size - kk)
ntt(inv_rev_hat, False)
char_hat = char + [0] * (size - len(char))
ntt(char_hat, False)


def square_mod(x):
    # x は、長さ d の多項式。x^2 mod C
    fa = x + [0] * (size - d)
    ntt(fa, False)
    for i in range(size):
        fa[i] = fa[i] * fa[i] % MOD
    ntt(fa, True)
    f = fa[:2 * d - 1]
    # 商 = rev( rev(f)[:kk] * inv_rev[:kk] )[:kk]
    rf = [f[2 * d - 2 - i] for i in range(kk)] + [0] * (size - kk)
    ntt(rf, False)
    for i in range(size):
        rf[i] = rf[i] * inv_rev_hat[i] % MOD
    ntt(rf, True)
    qr = [rf[kk - 1 - i] for i in range(kk)] + [0] * (size - kk)
    ntt(qr, False)
    for i in range(size):
        qr[i] = qr[i] * char_hat[i] % MOD
    ntt(qr, True)
    return [(f[i] - qr[i]) % MOD for i in range(d)]


def shift_mod(x):
    # x * t mod C（C はモニック）
    top = x[d - 1]
    res = [0] * d
    for i in range(d - 1, 0, -1):
        res[i] = x[i - 1]
    res[0] = 0
    if top != 0:
        for i in range(d):
            res[i] = (res[i] - top * char[i]) % MOD
    return res


result = [1] + [0] * (d - 1)
bits = []
e = k
while e > 0:
    bits.append(e & 1)
    e >>= 1
for idx in range(len(bits) - 1, -1, -1):
    result = square_mod(result)
    if bits[idx] == 1:
        result = shift_mod(result)

# a_(k + t) = sum_i result_i * a_(i + t)。t = 0 .. d - 1
rev_r = result[::-1]
corr = convolve(rev_r, ext[:2 * d])
b = [corr[d - 1 + t] for t in range(d)]
out = terms_from(b, m)
print(*out)
