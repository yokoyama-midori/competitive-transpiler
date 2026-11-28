# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/mul_modp_convolution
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


def primitive_root(p):
    if p == 2:
        return 1
    n = p - 1
    fs = []
    d = 2
    while d * d <= n:
        if n % d == 0:
            fs.append(d)
            while n % d == 0:
                n //= d
        d += 1
    if n > 1:
        fs.append(n)
    g = 2
    while True:
        ok = True
        for f in fs:
            if pow(g, (p - 1) // f, p) == 1:
                ok = False
                break
        if ok:
            return g
        g += 1


data = sys.stdin.buffer.read().split()
p = int(data[0])
a = [int(data[1 + i]) for i in range(p)]
b = [int(data[1 + p + i]) for i in range(p)]
sa = sum(a) % MOD
sb = sum(b) % MOD
c = [0] * p
c[0] = (a[0] * sb + b[0] * sa - a[0] * b[0]) % MOD
if p > 2:
    g = primitive_root(p)
    q = p - 1
    pw = [1] * q  # pw[x] = g^x mod p
    for x in range(1, q):
        pw[x] = pw[x - 1] * g % p
    fa = [a[pw[x]] for x in range(q)]
    fb = [b[pw[x]] for x in range(q)]
    prod = convolve(fa, fb)
    for x in range(len(prod)):
        k = pw[x % q]
        c[k] = (c[k] + prod[x]) % MOD
else:
    # p = 2: 添字は 0 と 1。1 * 1 = 1
    c[1] = a[1] * b[1] % MOD
print(*c)
