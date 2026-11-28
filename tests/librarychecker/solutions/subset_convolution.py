# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/subset_convolution
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
a = list(map(int, input().split()))
b = list(map(int, input().split()))
size = 1 << n

pc = [0] * size
for s in range(1, size):
    pc[s] = pc[s >> 1] + (s & 1)

# 次数（立っているビットの数）ごとに、部分集合についての和（ゼータ変換）をとる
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
# 次数ごとの畳み込み。h[k][s] = sum_{i + j = k} fa[i][s] * fb[j][s]
h = [[0] * size for _ in range(n + 1)]
for s in range(size):
    for i in range(n + 1):
        x = fa[i][s]
        if x == 0:
            continue
        for j in range(n + 1 - i):
            h[i + j][s] = (h[i + j][s] + x * fb[j][s]) % MOD
# メビウス変換を戻して、次数が一致するところだけを取る
for k in range(n + 1):
    r = h[k]
    for i in range(n):
        bit = 1 << i
        for s in range(size):
            if s & bit:
                r[s] = (r[s] - r[s ^ bit]) % MOD
print(*[h[pc[s]][s] for s in range(size)])
