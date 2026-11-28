# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/matrix_det_arbitrary_mod
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
a = [list(map(int, input().split())) for _ in range(n)]

# 法が素数とは限らないため、ユークリッドの互除法と同じ手順で、行を掃き出す
det = 1 % m
for col in range(n):
    for r in range(col + 1, n):
        while a[r][col] != 0:
            t = a[col][col] // a[r][col]
            for c in range(col, n):
                a[col][c] = (a[col][c] - t * a[r][c]) % m
            a[col], a[r] = a[r], a[col]
            det = -det % m
    det = det * a[col][col] % m
print(det % m)
