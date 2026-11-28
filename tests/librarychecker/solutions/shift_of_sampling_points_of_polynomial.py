# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/shift_of_sampling_points_of_polynomial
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
                a[i + k] = (u + v) % MOD
                a[i + k + half] = (u - v) % MOD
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



def batch_inverse(values):
    # 0 でない値の列の逆元を、1 回の pow で求める
    k = len(values)
    prefix = [1] * (k + 1)
    for i in range(k):
        prefix[i + 1] = prefix[i] * values[i] % MOD
    inv_all = pow(prefix[k], MOD - 2, MOD)
    result = [0] * k
    for i in range(k - 1, -1, -1):
        result[i] = inv_all * prefix[i] % MOD
        inv_all = inv_all * values[i] % MOD
    return result


def shift(f, c, m):
    # f(0), ..., f(n - 1) から、f(c), ..., f(c + m - 1) を求める（c は 0 以上 MOD 未満）
    n = len(f)
    if m == 0:
        return []
    if c < n:
        # 先頭の部分は、すでに分かっている
        head = f[c:min(n, c + m)]
        if len(head) == m:
            return head
        return head + shift(f, n, m - len(head))
    if c + m > MOD:
        first = MOD - c
        return shift(f, c, first) + shift(f, 0, m - first)
    # n <= c かつ c + m <= MOD。c + i - k は、どれも 0 でない
    fact = [1] * n
    for i in range(1, n):
        fact[i] = fact[i - 1] * i % MOD
    inv_fact = [1] * n
    inv_fact[n - 1] = pow(fact[n - 1], MOD - 2, MOD)
    for i in range(n - 1, 0, -1):
        inv_fact[i - 1] = inv_fact[i] * i % MOD
    # f(x) = (prod_j (x - j)) * sum_k g_k / (x - k)、g_k = f(k) * (-1)^(n-1-k) / (k! (n-1-k)!)
    g = []
    for k in range(n):
        v = f[k] * inv_fact[k] % MOD * inv_fact[n - 1 - k] % MOD
        g.append(v if (n - 1 - k) % 2 == 0 else (MOD - v) % MOD)
    # H[j] = 1 / (c - (n - 1) + j)、j = 0 .. n + m - 2
    xs = [c - (n - 1) + j for j in range(n + m - 1)]
    h = batch_inverse(xs)
    conv = convolve(g, h)
    # P_i = prod_{j=0}^{n-1} (c + i - j)
    p = 1
    for j in range(n):
        p = p * (c - j) % MOD
    ys = [c + i + 1 - n for i in range(m)]
    inv_ys = batch_inverse(ys)
    result = []
    for i in range(m):
        result.append(p * conv[i + n - 1] % MOD)
        if i + 1 < m:
            p = p * ((c + i + 1) % MOD) % MOD * inv_ys[i] % MOD
    return result


n, m, c = map(int, input().split())
f = list(map(int, input().split()))
print(*shift(f, c, m))
