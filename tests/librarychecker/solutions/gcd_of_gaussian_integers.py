# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/gcd_of_gaussian_integers
import sys

input = sys.stdin.readline


def round_div(num, den):
    # num / den に最も近い整数（den > 0）
    return (2 * num + den) // (2 * den)


def gaussian_gcd(a1, b1, a2, b2):
    while a2 != 0 or b2 != 0:
        # (a1 + b1 i) / (a2 + b2 i) = (a1 + b1 i)(a2 - b2 i) / (a2^2 + b2^2)
        norm = a2 * a2 + b2 * b2
        re = a1 * a2 + b1 * b2
        im = b1 * a2 - a1 * b2
        q1 = round_div(re, norm)
        q2 = round_div(im, norm)
        # 余り = (a1 + b1 i) - q (a2 + b2 i)
        r1 = a1 - (q1 * a2 - q2 * b2)
        r2 = b1 - (q1 * b2 + q2 * a2)
        a1, b1, a2, b2 = a2, b2, r1, r2
    return a1, b1


t = int(input())
out = []
for _ in range(t):
    a1, b1, a2, b2 = map(int, input().split())
    g = gaussian_gcd(a1, b1, a2, b2)
    out.append(f"{g[0]} {g[1]}")
print("\n".join(out))
