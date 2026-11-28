# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/product_of_polynomial_sequence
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



def multiply(a, b):
    if min(len(a), len(b)) <= 16:
        res = [0] * (len(a) + len(b) - 1)
        for i, x in enumerate(a):
            for j, y in enumerate(b):
                res[i + j] = (res[i + j] + x * y) % MOD
        return res
    return convolve(a, b)


n = int(input())
polys = []
for _ in range(n):
    row = list(map(int, input().split()))
    polys.append(row[1:])
# 2 つずつ掛けていく（積の次数が、全体の次数の和に収まるため、全体で O(D log^2 D)）
while len(polys) > 1:
    nxt = []
    for i in range(0, len(polys) - 1, 2):
        nxt.append(multiply(polys[i], polys[i + 1]))
    if len(polys) % 2 == 1:
        nxt.append(polys[-1])
    polys = nxt
# N = 0 のとき、積は 1
print(*(polys[0] if polys else [1]))
