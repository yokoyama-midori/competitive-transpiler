# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/min_plus_convolution_concave_arbitrary
import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
m = int(data[1])
a = [int(data[2 + i]) for i in range(n)]
b = [int(data[2 + n + j]) for j in range(m)]
INF = 1 << 62
# b の長さを、n の倍数にそろえる（足した分は、とても大きい値にして、答えに影響させない）
m_pad = (m + n - 1) // n * n
for j in range(m, m_pad):
    b.append(1 << 60)
c = [INF] * (m_pad + n)


def rect(k_lo, k_hi, j_lo, j_hi):
    # 行 k（k_lo 以上 k_hi 未満）、列 j（j_lo 以上 j_hi 未満）で、値は b[j] + a[k - j]。
    # a が凹なので、各行の最小値を取る j は、k について、増えない（単調）
    stack = [(k_lo, k_hi, j_lo, j_hi)]
    while stack:
        rl, rh, cl, ch = stack.pop()
        if rl >= rh:
            continue
        mid = (rl + rh) // 2
        best = INF
        bj = cl
        for j in range(cl, ch):
            v = b[j] + a[mid - j]
            if v < best:
                best = v
                bj = j
        if best < c[mid]:
            c[mid] = best
        stack.append((rl, mid, bj, ch))
        stack.append((mid + 1, rh, cl, bj + 1))


def lower(lo, hi):
    # 同じ範囲 [lo, hi) の k と j で、j <= k の組
    stack = [(lo, hi)]
    while stack:
        l, h = stack.pop()
        if h - l == 1:
            v = b[l] + a[0]
            if v < c[l]:
                c[l] = v
            continue
        mid = (l + h) // 2
        rect(mid, h, l, mid)
        stack.append((l, mid))
        stack.append((mid, h))


def upper(lo, hi):
    # 同じ範囲 [lo, hi) の k' と j で、k' < j の組。k = k' + n
    stack = [(lo, hi)]
    while stack:
        l, h = stack.pop()
        if h - l <= 1:
            continue
        mid = (l + h) // 2
        # 行は k = k' + n（k' は l 以上 mid 未満）、列は j（mid 以上 h 未満）
        rect(l + n, mid + n, mid, h)
        stack.append((l, mid))
        stack.append((mid, h))


s = 0
while s < m_pad:
    e = s + n
    lower(s, e)
    upper(s, e)
    s += n
print(*c[: n + m - 1])
