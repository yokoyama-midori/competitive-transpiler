# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sum_of_floor_of_linear
import sys

input = sys.stdin.readline

def floor_sum(n, m, a, b):
    # sum_{i=0}^{n-1} floor((a * i + b) / m)
    ans = 0
    while True:
        if a >= m:
            ans += (n - 1) * n // 2 * (a // m)
            a %= m
        if b >= m:
            ans += n * (b // m)
            b %= m
        y_max = a * n + b
        if y_max < m:
            break
        n = y_max // m
        b = y_max % m
        m, a = a, m
    return ans


t = int(input())
out = []
for _ in range(t):
    n, m, a, b = map(int, input().split())
    out.append(floor_sum(n, m, a, b))
print("\n".join(map(str, out)))
