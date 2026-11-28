# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/pow_of_matrix
import sys

input = sys.stdin.readline

MOD = 998244353

n, k = map(int, input().split())
a = [list(map(int, input().split())) for _ in range(n)]


def multiply(x, y):
    res = [[0] * n for _ in range(n)]
    for i in range(n):
        row = res[i]
        for t in range(n):
            v = x[i][t]
            if v == 0:
                continue
            yt = y[t]
            for j in range(n):
                row[j] = (row[j] + v * yt[j]) % MOD
    return res


result = [[1 if i == j else 0 for j in range(n)] for i in range(n)]
base = a
while k > 0:
    if k & 1:
        result = multiply(result, base)
    k >>= 1
    if k > 0:
        base = multiply(base, base)
for row in result:
    print(*row)
