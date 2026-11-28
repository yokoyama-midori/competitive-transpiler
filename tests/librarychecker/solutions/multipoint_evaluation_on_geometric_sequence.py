# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/multipoint_evaluation_on_geometric_sequence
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



n, m, a, r = map(int, input().split())
c = list(map(int, input().split()))
if r == 0:
    # 点は a, 0, 0, ...
    fa = 0
    for x in reversed(c):
        fa = (fa * a + x) % MOD
    print(*([fa] + [c[0]] * (m - 1)))
else:
    # Bluestein の方法: r^(i j) = r^(C(i + j, 2) - C(i, 2) - C(j, 2))
    inv_r = pow(r, MOD - 2, MOD)
    total = n + m
    # r^(C(k, 2)) と、inv_r^(C(k, 2))
    pw = [1] * total
    ipw = [1] * total
    rk = 1
    irk = 1
    for k in range(1, total):
        pw[k] = pw[k - 1] * rk % MOD
        ipw[k] = ipw[k - 1] * irk % MOD
        rk = rk * r % MOD
        irk = irk * inv_r % MOD
    u = []
    ak = 1
    for j in range(n):
        u.append(c[j] * ak % MOD * ipw[j] % MOD)
        ak = ak * a % MOD
    u.reverse()
    # f(a r^i) = r^(-C(i,2)) * sum_j u_j * r^(C(i + j, 2))
    conv = convolve(u, pw[:n + m - 1])
    print(*[conv[n - 1 + i] * ipw[i] % MOD for i in range(m)])
