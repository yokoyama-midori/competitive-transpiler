# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/many_aplusb
import sys

input = sys.stdin.readline

t = int(input())
out = []
for _ in range(t):
    a, b = map(int, input().split())
    out.append(a + b)
print("\n".join(map(str, out)))
