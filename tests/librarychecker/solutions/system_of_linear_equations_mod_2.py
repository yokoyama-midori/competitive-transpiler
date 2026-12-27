# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/system_of_linear_equations_mod_2
# Transpiler option: --bigint
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
a = [input().strip() for _ in range(n)]
bvec = input().strip()
# Encode each row as an integer of m coefficient bits plus 1 right-hand-side
# bit. Column j is bit m - j.
rows = [(int(a[i], 2) << 1) | int(bvec[i]) for i in range(n)]
pivots = []
rank = 0
for col in range(m):
    bit = m - col
    pivot = -1
    for r in range(rank, n):
        if (rows[r] >> bit) & 1:
            pivot = r
            break
    if pivot == -1:
        continue
    rows[rank], rows[pivot] = rows[pivot], rows[rank]
    for r in range(n):
        if r != rank and (rows[r] >> bit) & 1:
            rows[r] ^= rows[rank]
    pivots.append(col)
    rank += 1
if any(rows[r] == 1 for r in range(rank, n)):
    print(-1)
else:
    is_pivot = [False] * m
    for col in pivots:
        is_pivot[col] = True
    particular = [0] * m
    for r, col in enumerate(pivots):
        particular[col] = rows[r] & 1
    free = [j for j in range(m) if not is_pivot[j]]
    out = [str(len(free)), "".join(map(str, particular))]
    for f in free:
        d = [0] * m
        d[f] = 1
        for r, col in enumerate(pivots):
            d[col] = (rows[r] >> (m - f)) & 1
        out.append("".join(map(str, d)))
    print("\n".join(out))
