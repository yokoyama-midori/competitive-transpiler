# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/rational_approximation
import sys

input = sys.stdin.readline


from math import gcd

t = int(input())
out = []
for _ in range(t):
    n, x, y = map(int, input().split())
    g = gcd(x, y)
    x //= g
    y //= g
    if x <= n and y <= n:
        out.append(f"{x} {y} {x} {y}")
        continue
    # Stern-Brocot 木を、分子と分母が n 以下の範囲で、まとめて下る。lo <= x / y <= hi
    a, b = 0, 1
    c, d = 1, 0
    while True:
        moved = False
        # lo を、hi の方向へ、できるだけ進める: lo + t * hi <= x / y を満たす最大の t
        den = c * y - x * d
        if den > 0:
            t1 = (x * b - a * y) // den
            if c > 0:
                t1 = min(t1, (n - a) // c)
            if d > 0:
                t1 = min(t1, (n - b) // d)
            if t1 > 0:
                a += t1 * c
                b += t1 * d
                moved = True
        # hi を、lo の方向へ、できるだけ進める: hi + t * lo >= x / y を満たす最大の t
        den = x * b - a * y
        if den > 0:
            t2 = (c * y - x * d) // den
            if a > 0:
                t2 = min(t2, (n - c) // a)
            if b > 0:
                t2 = min(t2, (n - d) // b)
            if t2 > 0:
                c += t2 * a
                d += t2 * b
                moved = True
        if not moved:
            break
    out.append(f"{a} {b} {c} {d}")
print("\n".join(out))
