# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/counting_spanning_tree_undirected
import sys

input = sys.stdin.readline

MOD = 998244353

n, m = map(int, input().split())
lap = [[0] * n for _ in range(n)]
for _ in range(m):
    u, v = map(int, input().split())
    if u == v:
        continue
    lap[u][u] += 1
    lap[v][v] += 1
    lap[u][v] -= 1
    lap[v][u] -= 1

# ラプラシアンから、最後の行と列を除いた行列の行列式（行列木定理）
size = n - 1
a = [[x % MOD for x in lap[i][:size]] for i in range(size)]
det = 1
for col in range(size):
    pivot = -1
    for r in range(col, size):
        if a[r][col] != 0:
            pivot = r
            break
    if pivot == -1:
        det = 0
        break
    if pivot != col:
        a[pivot], a[col] = a[col], a[pivot]
        det = -det % MOD
    det = det * a[col][col] % MOD
    inv = pow(a[col][col], MOD - 2, MOD)
    for r in range(col + 1, size):
        if a[r][col] != 0:
            f = a[r][col] * inv % MOD
            for c in range(col, size):
                a[r][c] = (a[r][c] - f * a[col][c]) % MOD
print(det % MOD)
