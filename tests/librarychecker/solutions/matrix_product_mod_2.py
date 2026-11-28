# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/matrix_product_mod_2
# 変換のオプション: --int-overflow=promote
import sys

input = sys.stdin.readline

n, m, k = map(int, input().split())
a = [input().strip() for _ in range(n)]
b = [int(input().strip(), 2) for _ in range(m)]
out = []
for i in range(n):
    row = 0
    s = a[i]
    for j in range(m):
        if s[j] == "1":
            row ^= b[j]
    out.append(format(row, "0%db" % k))
print("\n".join(out))
