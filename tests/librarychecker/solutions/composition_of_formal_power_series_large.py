# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/composition_of_formal_power_series_large
import sys

sys.setrecursionlimit(10000)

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




def convolve(a, b):
    # a * b（長さ len(a) + len(b) - 1）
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


def middle_product(a, b):
    # c[i] = Σ_j b[j] a[i + j]（i = 0 .. len(a) - len(b)）
    size = 1
    while size < len(a):
        size *= 2
    fa = a + [0] * (size - len(a))
    fb = b[::-1] + [0] * (size - len(b))
    ntt(fa, False)
    ntt(fb, False)
    for i in range(size):
        fa[i] = fa[i] * fb[i] % MOD
    ntt(fa, True)
    # 巡回畳み込みだが、必要な範囲（len(b) - 1 以上、len(a) 未満）は、折り返しの影響を受けない
    return fa[len(b) - 1:len(a)]


def convolve_2d(f, g):
    # 2 変数の多項式の積（f[x][y]）。y の方向の幅を、積の幅にそろえて、1 列にして、畳み込む
    h1 = len(f)
    w1 = len(f[0])
    h2 = len(g)
    w2 = len(g[0])
    h = h1 + h2 - 1
    w = w1 + w2 - 1
    ff = [0] * (h1 * w)
    gg = [0] * (h2 * w)
    for x in range(h1):
        for y in range(w1):
            ff[w * x + y] = f[x][y]
    for x in range(h2):
        for y in range(w2):
            gg[w * x + y] = g[x][y]
    hh = convolve(ff, gg)
    result = []
    for x in range(h):
        result.append(hh[w * x: w * x + w])
    return result


def taylor_shift(f, c):
    # f(x) -> f(x + c)
    n = len(f)
    fact = [1] * n
    for i in range(1, n):
        fact[i] = fact[i - 1] * i % MOD
    inv_fact = [1] * n
    inv_fact[n - 1] = pow(fact[n - 1], MOD - 2, MOD)
    for i in range(n - 1, 0, -1):
        inv_fact[i - 1] = inv_fact[i] * i % MOD
    a = [f[i] * fact[i] % MOD for i in range(n)]
    a.reverse()
    b = [0] * n
    power = 1
    for i in range(n):
        b[i] = power * inv_fact[i] % MOD
        power = power * c % MOD
    prod = convolve(a, b)[:n]
    prod.reverse()
    return [prod[i] * inv_fact[i] % MOD for i in range(n)]


def composition(f, g):
    # f(g(x)) の先頭 len(f) 項（len(f) == len(g)）。べき級数の合成の、転置を用いた方法（Kinoshita, Li）。
    # [x^0] g = 0 に直してから、f(g) = Σ f_i g^i の転置である、[x^n] rev_h(x) g(x)^i の列挙を、
    # 分母 1 - y g(x) に対する Bostan-Mori 法（x の次数を半分、y の次数を 2 倍にしていく）で行う。
    n_deg = len(f) - 1
    f = f[:]
    g = g[:]
    c = g[0]
    g[0] = 0
    f = taylor_shift(f, c)

    def solve(G):
        n = len(G) - 1
        m = len(G[0]) - 1
        if n == 0:
            # g[0] = 0 としたので、G = 1。転置の問題では、入力をそのまま返す
            row = [0] * (m + 1)
            for j in range(len(f)):
                row[j] = f[j]
            return [row]
        G1 = [row[:] for row in G]
        for i in range(1, n + 1, 2):
            G1[i] = [(MOD - x) % MOD for x in G[i]]
        G2 = convolve_2d(G, G1)
        n2 = n // 2
        G2 = [G2[2 * i] for i in range(n2 + 1)]
        F = solve(G2)
        # F を、取り出す前の位置に入れて、畳み込みの転置（middle product）をとる
        a = [0] * (2 * (n + 1) * (2 * m + 1) - 1)
        for i in range(len(F)):
            i1 = 2 * i + (n % 2)
            for j in range(len(F[0])):
                a[i1 * (2 * m + 1) + j] = F[i][j]
        b = [0] * ((n + 1) * (2 * m + 1))
        for i in range(n + 1):
            for j in range(m + 1):
                b[i * (2 * m + 1) + j] = G1[i][j]
        a = middle_product(a, b)
        result = []
        for i in range(n + 1):
            result.append(a[(2 * m + 1) * i: (2 * m + 1) * i + m + 1])
        return result

    G = [[0, 0] for _ in range(n_deg + 1)]
    G[0][0] = 1
    for i in range(n_deg + 1):
        G[i][1] = (MOD - g[i]) % MOD
    F = solve(G)
    answer = [F[i][0] for i in range(n_deg + 1)]
    answer.reverse()
    return answer


data = sys.stdin.buffer.read().split()
n = int(data[0])
f_in = [int(data[1 + i]) for i in range(n)]
g_in = [int(data[1 + n + i]) for i in range(n)]
print(*composition(f_in, g_in))
