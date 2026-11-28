# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/multivariate_convolution_cyclic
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


def convolve(a, b, p):
    # 任意の法 p での畳み込み。3 つの NTT 素数で計算して、中国剰余定理（Garner の方法）で合わせる
    if len(a) == 0 or len(b) == 0:
        return []
    need = len(a) + len(b) - 1
    if min(len(a), len(b)) <= 40:
        res = [0] * need
        for i in range(len(a)):
            x = a[i]
            if x == 0:
                continue
            for j in range(len(b)):
                res[i + j] = (res[i + j] + x * b[j]) % p
        return res
    size = 1
    while size < need:
        size *= 2
    parts = []
    for pi in range(3):
        mod = PRIMES[pi]
        fa = [x % mod for x in a] + [0] * (size - len(a))
        fb = [x % mod for x in b] + [0] * (size - len(b))
        ntt(fa, False, pi)
        ntt(fb, False, pi)
        for i in range(size):
            fa[i] = fa[i] * fb[i] % mod
        ntt(fa, True, pi)
        parts.append(fa)
    m0 = PRIMES[0]
    m1 = PRIMES[1]
    m2 = PRIMES[2]
    inv_m0_m1 = pow(m0, m1 - 2, m1)
    inv_m01_m2 = pow(m0 * m1 % m2, m2 - 2, m2)
    m01_mod_p = m0 * m1 % p
    res = [0] * need
    for i in range(need):
        c0 = parts[0][i]
        c1 = parts[1][i]
        c2 = parts[2][i]
        t1 = (c1 - c0) % m1 * inv_m0_m1 % m1
        x01 = c0 + m0 * t1  # m0 * m1 未満
        t2 = (c2 - x01 % m2) % m2 * inv_m01_m2 % m2
        res[i] = (x01 + m01_mod_p * t2) % p
    return res


def dft(line, root, p):
    # F[i] = Σ_j line[j] * root^(i j)（root は、長さ n の 1 の冪根）
    n = len(line)
    if n < 100:
        out = [0] * n
        r_i = 1
        for i in range(n):
            acc = 0
            power = 1
            for j in range(n):
                acc = (acc + line[j] * power) % p
                power = power * r_i % p
            out[i] = acc
            r_i = r_i * root % p
        return out
    # チャープ Z 変換: root^(i j) = root^(C(i+j, 2)) / (root^(C(i, 2)) root^(C(j, 2)))
    inv_root = pow(root, p - 2, p)
    tri = [1] * (2 * n)
    inv_tri = [1] * n
    power = 1
    for i in range(1, 2 * n):
        tri[i] = tri[i - 1] * power % p
        power = power * root % p
    power = 1
    for i in range(1, n):
        inv_tri[i] = inv_tri[i - 1] * power % p
        power = power * inv_root % p
    scaled = [line[i] * inv_tri[i] % p for i in range(n)]
    scaled.reverse()
    prod = convolve(scaled, tri[: 2 * n - 1], p)
    return [prod[n - 1 + i] * inv_tri[i] % p for i in range(n)]


def primitive_root(p):
    if p == 2:
        return 1
    fs = []
    x = p - 1
    d = 2
    while d * d <= x:
        if x % d == 0:
            fs.append(d)
            while x % d == 0:
                x //= d
        d += 1
    if x > 1:
        fs.append(x)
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
k = int(data[1])
dims = [int(data[2 + i]) for i in range(k)]
total = 1
for d in dims:
    total *= d
pos = 2 + k
f = [int(data[pos + i]) for i in range(total)]
g = [int(data[pos + total + i]) for i in range(total)]
if k == 0:
    print(f[0] * g[0] % p)
    sys.exit()
r = primitive_root(p)
roots = [pow(r, (p - 1) // d, p) for d in dims]
inv_roots = [pow(x, p - 2, p) for x in roots]


def transform(arr, root_list):
    # 各変数について、その方向の、長さ n の列ごとに、離散フーリエ変換をする
    step = 1
    for axis in range(k):
        n = dims[axis]
        for start in range(total):
            if start % (step * n) < step:
                line = [arr[start + step * j] for j in range(n)]
                line = dft(line, root_list[axis], p)
                for j in range(n):
                    arr[start + step * j] = line[j]
        step *= n


transform(f, roots)
transform(g, roots)
for i in range(total):
    f[i] = f[i] * g[i] % p
transform(f, inv_roots)
inv_total = pow(total, p - 2, p)
print(*[x * inv_total % p for x in f])
