# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/number_of_subsequences
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
a = list(map(int, input().split()))
# 相異なる部分列の個数（空列を含む）。同じ値の前回の出現の直前の個数を、重複として引く
cur = 1
prev = {}
for x in a:
    new = (2 * cur - prev.get(x, 0)) % MOD
    prev[x] = cur
    cur = new
print((cur - 1) % MOD)
