# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/system_of_linear_equations
import sys

input = sys.stdin.readline

MOD = 998244353

n, m = map(int, input().split())
a = [list(map(int, input().split())) for _ in range(n)]
b = list(map(int, input().split()))
for i in range(n):
    a[i].append(b[i])

# 拡大係数行列を、被約階段形にする
pivots = []
rank = 0
for col in range(m):
    pivot = -1
    for r in range(rank, n):
        if a[r][col] != 0:
            pivot = r
            break
    if pivot == -1:
        continue
    a[pivot], a[rank] = a[rank], a[pivot]
    inv = pow(a[rank][col], MOD - 2, MOD)
    a[rank] = [x * inv % MOD for x in a[rank]]
    for r in range(n):
        if r != rank and a[r][col] != 0:
            f = a[r][col]
            row = a[rank]
            ar = a[r]
            for c in range(col, m + 1):
                ar[c] = (ar[c] - f * row[c]) % MOD
    pivots.append(col)
    rank += 1

if any(a[r][m] != 0 for r in range(rank, n)):
    print(-1)
else:
    particular = [0] * m
    for r, col in enumerate(pivots):
        particular[col] = a[r][m]
    is_pivot = [False] * m
    for col in pivots:
        is_pivot[col] = True
    free = [j for j in range(m) if not is_pivot[j]]
    print(len(free))
    print(*particular)
    for j in free:
        d = [0] * m
        d[j] = 1
        for r, col in enumerate(pivots):
            d[col] = (-a[r][j]) % MOD
        print(*d)
