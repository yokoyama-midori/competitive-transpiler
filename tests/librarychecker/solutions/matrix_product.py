# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/matrix_product
import sys

input = sys.stdin.readline

MOD = 998244353

n, m, k = map(int, input().split())
a = [list(map(int, input().split())) for _ in range(n)]
b = [list(map(int, input().split())) for _ in range(m)]

c = [[0] * k for _ in range(n)]
for i in range(n):
    ci = c[i]
    for t in range(m):
        x = a[i][t]
        if x == 0:
            continue
        bt = b[t]
        for j in range(k):
            ci[j] = (ci[j] + x * bt[j]) % MOD
for row in c:
    print(*row)
