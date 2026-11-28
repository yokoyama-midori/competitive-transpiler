# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/division_of_big_integers
# 変換のオプション: --int-overflow=promote
import sys

input = sys.stdin.readline

t = int(input())
out = []
for _ in range(t):
    a, b = input().split()
    q, r = divmod(int(a), int(b))
    out.append(f"{q} {r}")
print("\n".join(out))
