# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/kth_term_of_linearly_recurrent_sequence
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



d, k = map(int, input().split())
a = list(map(int, input().split()))
c = list(map(int, input().split()))
if d == 0:
    print(0)
else:
    # Bostan-Mori 法。a の母関数は P(x) / Q(x)、Q(x) = 1 - sum c_j x^j
    q = [1] + [(-x) % MOD for x in c]
    p = convolve(a, q)[:d]
    while k > 0:
        q_neg = [x if i % 2 == 0 else (-x) % MOD for i, x in enumerate(q)]
        u = convolve(p, q_neg)
        v = convolve(q, q_neg)
        p = u[k % 2::2][:d]
        q = v[0::2]
        k //= 2
    print(p[0] * pow(q[0], MOD - 2, MOD) % MOD if p else 0)
