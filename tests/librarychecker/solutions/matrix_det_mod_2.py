# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/matrix_det_mod_2
# 変換のオプション: --int-overflow=promote
import sys

input = sys.stdin.readline

n = int(input())
rows = [int(input().strip(), 2) for _ in range(n)]

# 各行を整数のビット列として掃き出す。階数が n なら 1、そうでなければ 0
ok = True
for bit in range(n - 1, -1, -1):
    col = n - 1 - bit
    pivot = -1
    for r in range(col, n):
        if (rows[r] >> bit) & 1:
            pivot = r
            break
    if pivot == -1:
        ok = False
        break
    rows[col], rows[pivot] = rows[pivot], rows[col]
    for r in range(col + 1, n):
        if (rows[r] >> bit) & 1:
            rows[r] ^= rows[col]
print(1 if ok else 0)
