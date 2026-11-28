# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/lcm_convolution
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
a = [0] + list(map(int, input().split()))
b = [0] + list(map(int, input().split()))

# 約数についての和 A[k] = sum_{d | k} a[d]。lcm(i, j) | k となるのは、i | k かつ j | k のとき
sa = [0] * (n + 1)
sb = [0] * (n + 1)
for d in range(1, n + 1):
    ad = a[d]
    bd = b[d]
    for m in range(d, n + 1, d):
        sa[m] += ad
        sb[m] += bd
c = [sa[k] % MOD * (sb[k] % MOD) % MOD for k in range(n + 1)]
# 約数についての和を戻す
for k in range(1, n + 1):
    ck = c[k] % MOD
    c[k] = ck
    for m in range(2 * k, n + 1, k):
        c[m] -= ck
print(*c[1:])
