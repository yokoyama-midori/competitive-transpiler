# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/inverse_matrix
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
a = [list(map(int, input().split())) for _ in range(n)]
# [A | I] を掃き出す
for i in range(n):
    a[i] += [1 if i == j else 0 for j in range(n)]

ok = True
for col in range(n):
    pivot = -1
    for r in range(col, n):
        if a[r][col] != 0:
            pivot = r
            break
    if pivot == -1:
        ok = False
        break
    a[pivot], a[col] = a[col], a[pivot]
    inv = pow(a[col][col], MOD - 2, MOD)
    a[col] = [x * inv % MOD for x in a[col]]
    for r in range(n):
        if r != col and a[r][col] != 0:
            f = a[r][col]
            row = a[col]
            ar = a[r]
            for c in range(col, 2 * n):
                ar[c] = (ar[c] - f * row[c]) % MOD
if ok:
    for i in range(n):
        print(*a[i][n:])
else:
    print(-1)
