# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/log_of_set_power_series
import sys

input = sys.stdin.readline

MOD = 998244353

def subset_convolution(n, a, b):
    # 長さ 2^n の列 a, b の、部分集合畳み込み（i & j = 0 のときの、i | j への畳み込み）
    size = 1 << n
    if n == 0:
        return [a[0] * b[0] % MOD]
    pc = [0] * size
    for s in range(1, size):
        pc[s] = pc[s >> 1] + (s & 1)
    fa = [[0] * size for _ in range(n + 1)]
    fb = [[0] * size for _ in range(n + 1)]
    for s in range(size):
        fa[pc[s]][s] = a[s]
        fb[pc[s]][s] = b[s]
    for k in range(n + 1):
        ra = fa[k]
        rb = fb[k]
        for i in range(n):
            bit = 1 << i
            for s in range(size):
                if s & bit:
                    ra[s] = (ra[s] + ra[s ^ bit]) % MOD
                    rb[s] = (rb[s] + rb[s ^ bit]) % MOD
    h = [[0] * size for _ in range(n + 1)]
    for s in range(size):
        for i in range(n + 1):
            x = fa[i][s]
            if x == 0:
                continue
            for j in range(n + 1 - i):
                h[i + j][s] = (h[i + j][s] + x * fb[j][s]) % MOD
    for k in range(n + 1):
        r = h[k]
        for i in range(n):
            bit = 1 << i
            for s in range(size):
                if s & bit:
                    r[s] = (r[s] - r[s ^ bit]) % MOD
    return [h[pc[s]][s] for s in range(size)]


n = int(input())
b = list(map(int, input().split()))
# f = f_lo + x_i * f_hi のとき、log(f) = log(f_lo) + x_i * (f_hi / f_lo)。f_lo の逆元も、次元ごとに作る
# 逆元: inv(g_lo + x * g_hi) = inv(g_lo) - x * (g_hi * inv(g_lo)^2)
inv = [pow(b[0], MOD - 2, MOD)]
result = [0]
for i in range(n):
    size = 1 << i
    f_hi = b[size:2 * size]
    quotient = subset_convolution(i, f_hi, inv)
    result = result + quotient
    sq = subset_convolution(i, quotient, inv)
    inv = inv + [(-x) % MOD for x in sq]
print(*result)
