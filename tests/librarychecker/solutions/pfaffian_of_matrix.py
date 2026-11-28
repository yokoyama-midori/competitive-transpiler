# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/pfaffian_of_matrix
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
size = 2 * n
a = [list(map(int, input().split())) for _ in range(size)]

# 歪対称行列のパフィアン。2 行 2 列ずつ、掃き出す
result = 1
for k in range(0, size, 2):
    pivot = -1
    for j in range(k + 1, size):
        if a[k][j] % MOD != 0:
            pivot = j
            break
    if pivot == -1:
        result = 0
        break
    if pivot != k + 1:
        # 行と列を入れ替える。符号が変わる
        a[k + 1], a[pivot] = a[pivot], a[k + 1]
        for row in a:
            row[k + 1], row[pivot] = row[pivot], row[k + 1]
        result = (MOD - result) % MOD
    result = result * a[k][k + 1] % MOD
    inv = pow(a[k][k + 1], MOD - 2, MOD)
    for i in range(k + 2, size):
        f = a[k][i] * inv % MOD
        if f == 0:
            continue
        # 行 i から f * 行 (k + 1) を引き、列 i から f * 列 (k + 1) を引く
        row_i = a[i]
        row_p = a[k + 1]
        for c in range(size):
            row_i[c] = (row_i[c] - f * row_p[c]) % MOD
        for r in range(size):
            a[r][i] = (a[r][i] - f * a[r][k + 1]) % MOD
print(result % MOD)
