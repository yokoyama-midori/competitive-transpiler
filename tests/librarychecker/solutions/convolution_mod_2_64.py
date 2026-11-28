# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/convolution_mod_2_64
# 変換のオプション: --int-overflow=promote
import sys

PRIMES = [998244353, 167772161, 469762049]  # どれも、原始根は 3

# NTT の回転因子の表: tables[素数の番号][逆変換か][段]
tables = [[[[] for _ in range(26)] for _ in range(2)] for _ in range(3)]


def get_roots(pi, level, invert):
    inv_flag = 1 if invert else 0
    table = tables[pi][inv_flag][level]
    if len(table) == 0:
        mod = PRIMES[pi]
        length = 1 << level
        w = pow(3, (mod - 1) // length, mod)
        if invert:
            w = pow(w, mod - 2, mod)
        half = length // 2
        table = [1] * half
        for k in range(1, half):
            table[k] = table[k - 1] * w % mod
        tables[pi][inv_flag][level] = table
    return table


def ntt(a, invert, pi):
    mod = PRIMES[pi]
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
        ws = get_roots(pi, level, invert)
        half = length // 2
        for i in range(0, n, length):
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * ws[k] % mod
                x = u + v
                if x >= mod:
                    x -= mod
                y = u - v
                if y < 0:
                    y += mod
                a[i + k] = x
                a[i + k + half] = y
        length *= 2
        level += 1
    if invert:
        inv_n = pow(n, mod - 2, mod)
        for i in range(n):
            a[i] = a[i] * inv_n % mod



LIMB_BITS = 22
LIMB_MASK = (1 << LIMB_BITS) - 1
MASK64 = (1 << 64) - 1


def transform(arr, size, pi):
    mod = PRIMES[pi]
    fa = [x % mod for x in arr] + [0] * (size - len(arr))
    ntt(fa, False, pi)
    return fa


data = sys.stdin.buffer.read().split()
n = int(data[0])
m = int(data[1])
a = [int(data[2 + i]) for i in range(n)]
b = [int(data[2 + n + i]) for i in range(m)]
need = n + m - 1
size = 1
while size < need:
    size *= 2
# 22 ビットずつの 3 つの数字に分ける。積の 2^64 を法とする値には、i + j <= 2 の組だけが関係する
limbs_a = [[(x >> (LIMB_BITS * s)) & LIMB_MASK for x in a] for s in range(3)]
limbs_b = [[(x >> (LIMB_BITS * s)) & LIMB_MASK for x in b] for s in range(3)]
# 各桁の組の和 sums[k] = Σ_{i+j=k} limbs_a[i] * limbs_b[j] を、3 つの素数で求める
sums_by_prime = []
for pi in range(3):
    mod = PRIMES[pi]
    fa = [transform(limbs_a[s], size, pi) for s in range(3)]
    fb = [transform(limbs_b[s], size, pi) for s in range(3)]
    per_k = []
    for k in range(3):
        acc = [0] * size
        for i in range(k + 1):
            j = k - i
            x = fa[i]
            y = fb[j]
            for t in range(size):
                acc[t] = (acc[t] + x[t] * y[t]) % mod
        ntt(acc, True, pi)
        per_k.append(acc)
    sums_by_prime.append(per_k)
m0 = PRIMES[0]
m1 = PRIMES[1]
m2 = PRIMES[2]
inv_m0_m1 = pow(m0, m1 - 2, m1)
inv_m01_m2 = pow(m0 * m1 % m2, m2 - 2, m2)
out = []
for t in range(need):
    total = 0
    for k in range(3):
        c0 = sums_by_prime[0][k][t]
        c1 = sums_by_prime[1][k][t]
        c2 = sums_by_prime[2][k][t]
        t1 = (c1 - c0) % m1 * inv_m0_m1 % m1
        x01 = c0 + m0 * t1
        t2 = (c2 - x01 % m2) % m2 * inv_m01_m2 % m2
        exact = x01 + m0 * m1 * t2
        total += exact << (LIMB_BITS * k)
    out.append(total & MASK64)
print(*out)
