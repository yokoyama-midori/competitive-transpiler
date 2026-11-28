# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/convolution_mod
import sys

input = sys.stdin.readline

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


n, m = map(int, input().split())
a = list(map(int, input().split()))
b = list(map(int, input().split()))
size = 1
while size < n + m - 1:
    size <<= 1
fa = a + [0] * (size - n)
fb = b + [0] * (size - m)
ntt(fa, False)
ntt(fb, False)
for i in range(size):
    fa[i] = fa[i] * fb[i] % MOD
ntt(fa, True)
print(*fa[: n + m - 1])
