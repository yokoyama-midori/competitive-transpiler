# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/counting_spanning_tree_directed
import sys

input = sys.stdin.readline

MOD = 998244353

n, m, r = map(int, input().split())
lap = [[0] * n for _ in range(n)]
for _ in range(m):
    u, v = map(int, input().split())
    if u == v:
        continue
    # 根から出る有向全域木では、根以外の各頂点が、入ってくる辺を 1 本だけ選ぶ
    lap[v][v] += 1
    lap[v][u] -= 1

# 根の行と列を除いた行列の行列式
idx = [i for i in range(n) if i != r]
size = n - 1
a = [[lap[i][j] % MOD for j in idx] for i in idx]
det = 1
for col in range(size):
    pivot = -1
    for row in range(col, size):
        if a[row][col] != 0:
            pivot = row
            break
    if pivot == -1:
        det = 0
        break
    if pivot != col:
        a[pivot], a[col] = a[col], a[pivot]
        det = -det % MOD
    det = det * a[col][col] % MOD
    inv = pow(a[col][col], MOD - 2, MOD)
    for row in range(col + 1, size):
        if a[row][col] != 0:
            f = a[row][col] * inv % MOD
            for c in range(col, size):
                a[row][c] = (a[row][c] - f * a[col][c]) % MOD
print(det % MOD)
