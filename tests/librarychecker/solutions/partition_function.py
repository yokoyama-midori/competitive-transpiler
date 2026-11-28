# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/partition_function
import sys

MOD = 998244353

n = int(sys.stdin.readline())
p = [0] * (n + 1)
p[0] = 1
# 五角数定理: p(i) = sum_k (-1)^(k+1) * (p(i - k(3k-1)/2) + p(i - k(3k+1)/2))
for i in range(1, n + 1):
    s = 0
    k = 1
    while True:
        g1 = k * (3 * k - 1) // 2
        if g1 > i:
            break
        sign = 1 if k % 2 == 1 else -1
        s += sign * p[i - g1]
        g2 = k * (3 * k + 1) // 2
        if g2 <= i:
            s += sign * p[i - g2]
        k += 1
    p[i] = s % MOD
print(*p)
