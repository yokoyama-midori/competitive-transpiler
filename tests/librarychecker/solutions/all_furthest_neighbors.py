# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/all_furthest_neighbors
import sys

input = sys.stdin.readline

import sys

data = sys.stdin.buffer.read().split()
t = int(data[0])
pos = 1
out = []
for _ in range(t):
    n = int(data[pos])
    pos += 1
    xs = [0] * (2 * n)
    ys = [0] * (2 * n)
    for i in range(n):
        xs[i] = xs[i + n] = int(data[pos])
        ys[i] = ys[i + n] = int(data[pos + 1])
        pos += 2
    # 頂点 i から最も遠い頂点の番号（倍にした配列の中で、i+1 以上 i+n-1 以下）は、i について単調に増える
    best = [0] * n
    stack = [(0, n - 1, 1, 2 * n - 2)]
    while stack:
        ilo, ihi, jlo, jhi = stack.pop()
        if ilo > ihi:
            continue
        mid = (ilo + ihi) // 2
        lo = max(jlo, mid + 1)
        hi = min(jhi, mid + n - 1)
        bj = lo
        bd = -1
        mx = xs[mid]
        my = ys[mid]
        for j in range(lo, hi + 1):
            dx = xs[j] - mx
            dy = ys[j] - my
            d = dx * dx + dy * dy
            if d >= bd:  # 同じ距離なら、番号が大きいほうを選ぶ
                bd = d
                bj = j
        best[mid] = bj % n
        stack.append((ilo, mid - 1, jlo, bj))
        stack.append((mid + 1, ihi, bj, jhi))
    out.append(" ".join(map(str, best)))
print("\n".join(out))
