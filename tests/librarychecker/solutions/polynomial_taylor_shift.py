# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/polynomial_taylor_shift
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


n, c = map(int, input().split())
a = list(map(int, input().split()))

fact = [1] * (n + 1)
for i in range(1, n + 1):
    fact[i] = fact[i - 1] * i % MOD
inv_fact = [1] * (n + 1)
inv_fact[n] = pow(fact[n], MOD - 2, MOD)
for i in range(n, 0, -1):
    inv_fact[i - 1] = inv_fact[i] * i % MOD

# b_j * j! = sum_{i >= j} (a_i * i!) * (c^(i-j) / (i-j)!)。a_i * i! を逆順に並べて、畳み込む
p = [a[n - 1 - i] * fact[n - 1 - i] % MOD for i in range(n)]
pw = [1] * n
for i in range(1, n):
    pw[i] = pw[i - 1] * (c % MOD) % MOD
r = [pw[i] * inv_fact[i] % MOD for i in range(n)]
prod = convolve(p, r)
b = [prod[n - 1 - j] * inv_fact[j] % MOD for j in range(n)]
print(*b)
