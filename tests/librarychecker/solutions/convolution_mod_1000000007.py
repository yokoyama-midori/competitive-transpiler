# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/convolution_mod_1000000007
import sys

input = sys.stdin.readline


MOD = 1000000007

# 3 つの NTT 向きの素数と、その原始根
PRIMES = [(998244353, 3), (167772161, 3), (469762049, 3)]


def ntt(a, invert, mod, root):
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
        w = pow(root, (mod - 1) // length, mod)
        if invert:
            w = pow(w, mod - 2, mod)
        half = length // 2
        ws = [1] * half
        for k in range(1, half):
            ws[k] = ws[k - 1] * w % mod
        for i in range(0, n, length):
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * ws[k] % mod
                a[i + k] = (u + v) % mod
                a[i + k + half] = (u - v) % mod
        length *= 2
    if invert:
        inv_n = pow(n, mod - 2, mod)
        for i in range(n):
            a[i] = a[i] * inv_n % mod


def convolve_mod(a, b, mod, root):
    need = len(a) + len(b) - 1
    size = 1
    while size < need:
        size *= 2
    fa = [x % mod for x in a] + [0] * (size - len(a))
    fb = [x % mod for x in b] + [0] * (size - len(b))
    ntt(fa, False, mod, root)
    ntt(fb, False, mod, root)
    for i in range(size):
        fa[i] = fa[i] * fb[i] % mod
    ntt(fa, True, mod, root)
    return fa[:need]


n, m = map(int, input().split())
a = list(map(int, input().split()))
b = list(map(int, input().split()))
results = [convolve_mod(a, b, p, g) for p, g in PRIMES]
p1, p2, p3 = PRIMES[0][0], PRIMES[1][0], PRIMES[2][0]
inv_p1_mod_p2 = pow(p1, p2 - 2, p2)
inv_p1p2_mod_p3 = pow(p1 * p2 % p3, p3 - 2, p3)
p1p2_mod = p1 * p2 % MOD
out = []
for i in range(n + m - 1):
    r1 = results[0][i]
    r2 = results[1][i]
    r3 = results[2][i]
    # Garner 法: x = r1 + p1 * k1 + p1 * p2 * k2
    k1 = (r2 - r1) % p2 * inv_p1_mod_p2 % p2
    x12 = r1 + p1 * k1
    k2 = (r3 - x12 % p3) % p3 * inv_p1p2_mod_p3 % p3
    out.append((x12 % MOD + p1p2_mod * k2) % MOD)
print(*out)
