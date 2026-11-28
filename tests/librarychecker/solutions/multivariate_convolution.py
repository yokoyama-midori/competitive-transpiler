# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/multivariate_convolution
import sys

MOD = 998244353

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



data = sys.stdin.buffer.read().split()
k = int(data[0])
dims = [int(data[1 + i]) for i in range(k)]
total = 1
for d in dims:
    total *= d
pos = 1 + k
if k == 0:
    print(int(data[pos]) * int(data[pos + 1]) % MOD)
    sys.exit()
f_in = [int(data[pos + i]) for i in range(total)]
g_in = [int(data[pos + total + i]) for i in range(total)]

# 添字 i = i_1 + i_2 N_1 + ... を、そのまま 1 変数の多項式の指数にして掛けると、桁の繰り上がりで、別の項と混ざる。
# 繰り上がりの回数が分かるように、chi(i) = Σ_j floor(i / (N_1 ... N_j))（j = 1 .. k - 1）で、k 個の組に分ける。
# 繰り上がりがない（x + y = i のとき chi(i) = chi(x) + chi(y)）組だけが、組の番号の和が、chi(i) と、k を法として一致する。
bases = []
b = 1
for j in range(k - 1):
    b *= dims[j]
    bases.append(b)


def chi(x):
    s = 0
    for b in bases:
        s += x // b
    return s


klass = [chi(i) % k for i in range(total)]
size = 1
while size < 2 * total:
    size *= 2
f_hat = [[0] * size for _ in range(k)]
g_hat = [[0] * size for _ in range(k)]
for i in range(total):
    f_hat[klass[i]][i] = f_in[i]
    g_hat[klass[i]][i] = g_in[i]
for j in range(k):
    ntt(f_hat[j], False)
    ntt(g_hat[j], False)
result = [0] * total
inv_size = pow(size, MOD - 2, MOD)
for target in range(k):
    acc = [0] * size
    for l in range(k):
        r = (target - l) % k
        fl = f_hat[l]
        gr = g_hat[r]
        for i in range(size):
            acc[i] = (acc[i] + fl[i] * gr[i]) % MOD
    ntt(acc, True)
    for i in range(total):
        if klass[i] == target:
            result[i] = acc[i]
print(*result)
