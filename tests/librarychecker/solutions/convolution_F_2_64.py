# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/convolution_F_2_64
# Convolution over GF(2^64) with P(x) = x^64 + x^4 + x^3 + x + 1, using an
# additive FFT (the polynomial x^64 + x^4 + x^3 + x + 1 is not NTT-friendly).
import sys

MASK = (1 << 64) - 1
POLY = 0b11011  # x^4 + x^3 + x + 1
DIGITS = "0123456789"
TAB = [0] * 16

BT = []
DT = []
GARR = []
AUX = []


def mul_x(v):
    return ((v << 1) & MASK) ^ (POLY if ((v >> 63) & 1) else 0)


def gf_mul(a, b):
    TAB[1] = b
    for i in range(2, 16):
        t = mul_x(TAB[i >> 1])
        if i & 1:
            t ^= b
        TAB[i] = t
    res = 0
    for k in range(16):
        v = TAB[(a >> (4 * k)) & 15]
        if k == 0:
            res ^= v
        else:
            sh = 4 * k
            hi = (v >> (64 - sh)) & ((1 << sh) - 1)
            lo = (v << sh) & MASK
            res ^= lo ^ hi ^ (hi << 1) ^ (hi << 3) ^ (hi << 4)
    return res & MASK


def gf_pow(a, e):
    r = 1
    while e:
        if e & 1:
            r = gf_mul(r, a)
        a = gf_mul(a, a)
        e >>= 1
    return r


def gf_inv(a):
    t = gf_pow(a, (1 << 63) - 1)
    return gf_mul(t, t)


def gen(bs):
    lg = len(bs)
    g = [0] * (1 << lg)
    for k in range(lg):
        base = 1 << k
        bk = bs[k]
        for i in range(base):
            g[base + i] = g[i] ^ bk
    return g


def data_init(lg):
    bt = BT[lg]
    b_inv = gf_inv(bt[-1])
    gm = [0] * (lg - 1)
    for i in range(lg - 1):
        gm[i] = gf_mul(bt[i], b_inv)
    dt = [0] * (lg - 1)
    for i in range(lg - 1):
        dt[i] = gf_mul(gm[i], gm[i]) ^ gm[i]
    GARR[lg] = gen(gm)
    AUX[lg] = [0] * (1 << lg)
    DT[lg] = dt


def prepare(lg):
    global BT, DT, GARR, AUX
    if len(BT) > lg:
        return
    BT = [[0] for _ in range(lg + 1)]
    DT = [[0] for _ in range(lg + 1)]
    GARR = [[0] for _ in range(lg + 1)]
    AUX = [[0] for _ in range(lg + 1)]
    if lg == 0:
        return
    state = 88172645463325252
    vec = []
    while len(vec) < lg:
        vec = []
        state = (state * 6364136223846793005 + 1442695040888963407) & MASK
        x = state
        while x != 0:
            vec.append(x)
            x = gf_mul(x, x) ^ x
    vec = vec[len(vec) - lg:]
    BT[lg] = vec
    for k in range(lg, 0, -1):
        data_init(k)
        BT[k - 1] = DT[k]


def taylor(f, off, n):
    m = n // 4
    while m >= 1:
        t = 0
        while t < n:
            for i in range(m):
                b = f[off + t + m + i]
                c = f[off + t + 2 * m + i]
                d = f[off + t + 3 * m + i]
                f[off + t + m + i] = b ^ c ^ d
                f[off + t + 2 * m + i] = c ^ d
            t += 4 * m
        m //= 2


def taylor_inv(f, off, n):
    m = 1
    while 4 * m <= n:
        t = 0
        while t < n:
            for i in range(m):
                b = f[off + t + m + i]
                c = f[off + t + 2 * m + i]
                d = f[off + t + 3 * m + i]
                f[off + t + m + i] = b ^ c
                f[off + t + 2 * m + i] = c ^ d
            t += 4 * m
        m *= 2


def fft(f, off, n, inverse):
    if n == 1:
        return
    if n == 2:
        f[off + 1] ^= f[off]
        return
    lg = n.bit_length() - 1
    g = GARR[lg]
    aux = AUX[lg]
    half = n >> 1
    if not inverse:
        taylor(f, off, n)
        for i in range(half):
            aux[i] = f[off + 2 * i]
            aux[half + i] = f[off + 2 * i + 1]
        fft(aux, 0, half, False)
        fft(aux, half, half, False)
        for i in range(half):
            a = aux[i] ^ gf_mul(g[i], aux[half + i])
            b = a ^ aux[half + i]
            f[off + i] = a
            f[off + half + i] = b
    else:
        for i in range(half):
            a = f[off + i]
            b = f[off + half + i]
            aux[half + i] = a ^ b
            aux[i] = a ^ gf_mul(g[i], aux[half + i])
        fft(aux, 0, half, True)
        fft(aux, half, half, True)
        for i in range(half):
            f[off + 2 * i] = aux[i]
            f[off + 2 * i + 1] = aux[half + i]
        taylor_inv(f, off, n)


def u64_to_str(x):
    if x == 0:
        return "0"
    out = ""
    while x != 0:
        hi = (x >> 32) & 4294967295
        lo = x & 4294967295
        q_hi = hi // 10
        rest = (hi - q_hi * 10) * 4294967296 + lo
        q_lo = rest // 10
        out = DIGITS[rest - q_lo * 10] + out
        x = (q_hi << 32) | q_lo
    return out


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = int(data[1])
    a = [int(data[2 + i]) for i in range(n)]
    b = [int(data[2 + n + i]) for i in range(m)]
    data = [""]

    need = n + m - 1
    lg = 0
    while (1 << lg) < need:
        lg += 1
    prepare(lg)
    size = 1 << lg
    a = a + [0] * (size - n)
    b = b + [0] * (size - m)
    fft(a, 0, size, False)
    fft(b, 0, size, False)
    for i in range(size):
        a[i] = gf_mul(a[i], b[i])
    fft(a, 0, size, True)

    write = sys.stdout.write
    step = 8192
    for start in range(0, need, step):
        end = min(start + step, need)
        if start:
            write(" ")
        parts = []
        for i in range(start, end):
            value = a[i]
            parts.append(str(value) if value >= 0 else u64_to_str(value))
        write(" ".join(parts))
    write("\n")


main()
