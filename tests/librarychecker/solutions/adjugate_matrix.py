# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/adjugate_matrix
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
a = [list(map(int, input().split())) for _ in range(n)]


def rref(matrix, rows, cols):
    # 被約階段形にして、(行列、主成分の列の一覧) を返す
    m = [row[:] for row in matrix]
    pivots = []
    r = 0
    for c in range(cols):
        pivot = -1
        for i in range(r, rows):
            if m[i][c] % MOD != 0:
                pivot = i
                break
        if pivot == -1:
            continue
        m[r], m[pivot] = m[pivot], m[r]
        inv = pow(m[r][c], MOD - 2, MOD)
        m[r] = [x * inv % MOD for x in m[r]]
        for i in range(rows):
            if i != r and m[i][c] != 0:
                f = m[i][c]
                ri = m[i]
                rr = m[r]
                for k in range(cols):
                    ri[k] = (ri[k] - f * rr[k]) % MOD
        pivots.append(c)
        r += 1
        if r == rows:
            break
    return m, pivots


def determinant(matrix, size):
    m = [row[:] for row in matrix]
    det = 1
    for c in range(size):
        pivot = -1
        for i in range(c, size):
            if m[i][c] != 0:
                pivot = i
                break
        if pivot == -1:
            return 0
        if pivot != c:
            m[c], m[pivot] = m[pivot], m[c]
            det = (MOD - det) % MOD
        det = det * m[c][c] % MOD
        inv = pow(m[c][c], MOD - 2, MOD)
        for i in range(c + 1, size):
            if m[i][c] != 0:
                f = m[i][c] * inv % MOD
                for k in range(c, size):
                    m[i][k] = (m[i][k] - f * m[c][k]) % MOD
    return det


def kernel_vector(matrix, rows, cols):
    # 行列の右零空間（次元 1）の基底。被約階段形から求める
    m, pivots = rref(matrix, rows, cols)
    is_pivot = [False] * cols
    for c in pivots:
        is_pivot[c] = True
    free = [c for c in range(cols) if not is_pivot[c]][0]
    vec = [0] * cols
    vec[free] = 1
    for r, c in enumerate(pivots):
        vec[c] = (MOD - m[r][free]) % MOD
    return vec


m_all, pivots = rref(a, n, n)
rank = len(pivots)
result = [[0] * n for _ in range(n)]
if rank == n:
    # 逆行列は、[A | I] の掃き出しで求め、行列式を掛ける
    aug = [a[i][:] + [1 if i == j else 0 for j in range(n)] for i in range(n)]
    reduced, _ = rref(aug, n, 2 * n)
    det = determinant(a, n)
    for i in range(n):
        for j in range(n):
            result[i][j] = det * reduced[i][n + j] % MOD
elif rank == n - 1:
    # adj(A) = c * u v^T（u は A u = 0、v は v^T A = 0）。1 つの余因子から、c を求める
    u = kernel_vector(a, n, n)
    at = [[a[j][i] for j in range(n)] for i in range(n)]
    v = kernel_vector(at, n, n)
    found = False
    for i in range(n):
        if u[i] == 0:
            continue
        for j in range(n):
            if v[j] == 0:
                continue
            # adj[i][j] = (-1)^(i + j) * (A から j 行と i 列を除いた行列式)
            sub = [[a[r][c] for c in range(n) if c != i] for r in range(n) if r != j]
            cof = determinant(sub, n - 1) if n > 1 else 1
            if (i + j) % 2 == 1:
                cof = (MOD - cof) % MOD
            coef = cof * pow(u[i] * v[j] % MOD, MOD - 2, MOD) % MOD
            for x in range(n):
                for y in range(n):
                    result[x][y] = coef * u[x] % MOD * v[y] % MOD
            found = True
            break
        if found:
            break
for row in result:
    print(*row)
