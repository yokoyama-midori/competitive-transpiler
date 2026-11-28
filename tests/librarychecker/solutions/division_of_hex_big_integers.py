# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/division_of_hex_big_integers
# 変換のオプション: --int-overflow=promote
import sys

input = sys.stdin.readline

t = int(input())
out = []
for _ in range(t):
    a, b = input().split()
    q, r = divmod(int(a, 16), int(b, 16))
    out.append(f"{format(q, 'x')} {format(r, 'x')}")
print("\n".join(out))
