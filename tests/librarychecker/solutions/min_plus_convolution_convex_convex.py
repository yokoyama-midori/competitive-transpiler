# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/min_plus_convolution_convex_convex
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
a = list(map(int, input().split()))
b = list(map(int, input().split()))

# 凸な列の min-plus 畳み込みは、階差を小さい順にマージしたもの
c = [a[0] + b[0]]
i = 0
j = 0
while i < n - 1 or j < m - 1:
    if j == m - 1 or (i < n - 1 and a[i + 1] - a[i] <= b[j + 1] - b[j]):
        c.append(c[-1] + a[i + 1] - a[i])
        i += 1
    else:
        c.append(c[-1] + b[j + 1] - b[j])
        j += 1
print(*c)
