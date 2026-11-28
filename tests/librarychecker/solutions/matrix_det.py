# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/matrix_det
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
a = [list(map(int, input().split())) for _ in range(n)]

det = 1
for col in range(n):
    pivot = -1
    for r in range(col, n):
        if a[r][col] != 0:
            pivot = r
            break
    if pivot == -1:
        det = 0
        break
    if pivot != col:
        a[pivot], a[col] = a[col], a[pivot]
        det = -det % MOD
    det = det * a[col][col] % MOD
    inv = pow(a[col][col], MOD - 2, MOD)
    for r in range(col + 1, n):
        if a[r][col] != 0:
            f = a[r][col] * inv % MOD
            for c in range(col, n):
                a[r][c] = (a[r][c] - f * a[col][c]) % MOD
print(det)
