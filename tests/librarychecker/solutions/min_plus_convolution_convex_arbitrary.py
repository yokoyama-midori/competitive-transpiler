# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/min_plus_convolution_convex_arbitrary
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
a = list(map(int, input().split()))
b = list(map(int, input().split()))

# c[k] = min_j (b[j] + a[k - j])。a が凸なので、最小を与える j は、k について単調。分割統治で求める
size = n + m - 1
c = [0] * size
stack = [(0, size - 1, 0, m - 1)]
while stack:
    k_lo, k_hi, j_lo, j_hi = stack.pop()
    if k_lo > k_hi:
        continue
    k = (k_lo + k_hi) // 2
    lo = max(j_lo, k - n + 1)
    hi = min(j_hi, k)
    best = None
    best_j = lo
    for j in range(lo, hi + 1):
        v = b[j] + a[k - j]
        if best is None or v < best:
            best = v
            best_j = j
    c[k] = best
    stack.append((k_lo, k - 1, j_lo, best_j))
    stack.append((k + 1, k_hi, best_j, j_hi))
print(*c)
