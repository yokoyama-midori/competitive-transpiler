# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/min_of_mod_of_linear
import sys

input = sys.stdin.readline


def first_in_range(m, a, l, r):
    # l <= (a * x) mod m <= r となる最小の x >= 0（0 <= l <= r < m）。なければ -1
    if l == 0:
        return 0
    a %= m
    if a == 0:
        return -1
    k = (l + a - 1) // a
    if a * k <= r:
        return k
    y = first_in_range(a, m % a, a - r % a, a - l % a)
    if y == -1:
        return -1
    return (l + m * y + a - 1) // a


def min_mod_linear(n, m, a, b):
    # min_{0 <= x < n} (a x + b) mod m。値の更新（それまでより小さい値が出る位置）を、まとめて飛ばしながら探す
    a %= m
    v = b % m
    x = 0
    while v > 0 and x < n - 1:
        d = first_in_range(m, a, m - v, m - 1)
        if d == -1 or x + d > n - 1:
            break
        # d だけ進むと、値は delta だけ減る
        delta = m - a * d % m
        t = min(v // delta, (n - 1 - x) // d)
        v -= t * delta
        x += t * d
    return v


t = int(input())
out = []
for _ in range(t):
    n, m, a, b = map(int, input().split())
    out.append(min_mod_linear(n, m, a, b))
print("\n".join(map(str, out)))
