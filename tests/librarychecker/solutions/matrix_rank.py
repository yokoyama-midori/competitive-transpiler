# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/matrix_rank
import sys

MOD = 998244353

data = sys.stdin.read().split()
n = int(data[0])
m = int(data[1])
a = [[int(data[2 + i * m + j]) for j in range(m)] for i in range(n)]

rank = 0
for col in range(m):
    pivot = -1
    for r in range(rank, n):
        if a[r][col] != 0:
            pivot = r
            break
    if pivot == -1:
        continue
    a[pivot], a[rank] = a[rank], a[pivot]
    inv = pow(a[rank][col], MOD - 2, MOD)
    for r in range(rank + 1, n):
        if a[r][col] != 0:
            f = a[r][col] * inv % MOD
            for c in range(col, m):
                a[r][c] = (a[r][c] - f * a[rank][c]) % MOD
    rank += 1
print(rank)
