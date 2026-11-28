# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/multiplication_of_hex_big_integers
# 変換のオプション: --int-overflow=promote
import sys

input = sys.stdin.readline

t = int(input())
out = []
for _ in range(t):
    a, b = input().split()
    out.append(format(int(a, 16) * int(b, 16), "x"))
print("\n".join(out))
