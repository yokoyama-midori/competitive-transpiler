# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/characteristic_polynomial
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
a = [list(map(int, input().split())) for _ in range(n)]

# ヘッセンベルグ形への相似変換
for j in range(n - 2):
    p = -1
    for i in range(j + 1, n):
        if a[i][j] != 0:
            p = i
            break
    if p == -1:
        continue
    if p != j + 1:
        a[p], a[j + 1] = a[j + 1], a[p]
        for row in a:
            row[p], row[j + 1] = row[j + 1], row[p]
    inv = pow(a[j + 1][j], MOD - 2, MOD)
    for i in range(j + 2, n):
        f = a[i][j] * inv % MOD
        if f == 0:
            continue
        ri = a[i]
        rj = a[j + 1]
        for c in range(n):
            ri[c] = (ri[c] - f * rj[c]) % MOD
        for r in range(n):
            a[r][j + 1] = (a[r][j + 1] + f * a[r][i]) % MOD

# p_{k+1}(x) = (x - a[k][k]) p_k(x) - sum_{i<k} a[i][k] * (prod_{j=i+1..k} a[j][j-1]) * p_i(x)
polys = [[1]]
for k in range(n):
    prev = polys[k]
    nxt = [0] * (k + 2)
    for i in range(k + 1):
        nxt[i + 1] = (nxt[i + 1] + prev[i]) % MOD
        nxt[i] = (nxt[i] - a[k][k] * prev[i]) % MOD
    coef = 1
    for i in range(k - 1, -1, -1):
        coef = coef * a[i + 1][i] % MOD
        scale = coef * a[i][k] % MOD
        if scale == 0:
            continue
        pi = polys[i]
        for d in range(len(pi)):
            nxt[d] = (nxt[d] - scale * pi[d]) % MOD
    polys.append(nxt)
print(*polys[n])
