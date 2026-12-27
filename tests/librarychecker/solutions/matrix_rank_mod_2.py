# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/matrix_rank_mod_2
# Transpiler option: --bigint
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
rows = []
for _ in range(n):
    rows.append(int(input().strip() or "0", 2))

# Eliminate each row as an integer bit string
rank = 0
for bit in range(m - 1, -1, -1):
    pivot = -1
    for r in range(rank, n):
        if (rows[r] >> bit) & 1:
            pivot = r
            break
    if pivot == -1:
        continue
    rows[rank], rows[pivot] = rows[pivot], rows[rank]
    for r in range(rank + 1, n):
        if (rows[r] >> bit) & 1:
            rows[r] ^= rows[rank]
    rank += 1
print(rank)
