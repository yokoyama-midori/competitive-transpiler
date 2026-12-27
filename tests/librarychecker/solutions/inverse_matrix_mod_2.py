# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/inverse_matrix_mod_2
# Transpiler option: --bigint
import sys

input = sys.stdin.readline

n = int(input())
# Pack each row into an integer bit string, append the identity on the right,
# and eliminate (the first character is the highest bit)
rows = []
for i in range(n):
    s = input().strip()
    rows.append((int(s, 2) << n) | (1 << (n - 1 - i)))
ok = True
for col in range(n):
    bit = 2 * n - 1 - col
    pivot = -1
    for r in range(col, n):
        if (rows[r] >> bit) & 1:
            pivot = r
            break
    if pivot == -1:
        ok = False
        break
    rows[col], rows[pivot] = rows[pivot], rows[col]
    for r in range(n):
        if r != col and (rows[r] >> bit) & 1:
            rows[r] ^= rows[col]
if not ok:
    print(-1)
else:
    mask = (1 << n) - 1
    print("\n".join(format(rows[i] & mask, "0%db" % n) for i in range(n)))
