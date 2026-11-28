# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/static_convex_hull
import sys

input = sys.stdin.readline


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


t = int(input())
out = []
for _ in range(t):
    n = int(input())
    pts = []
    for _ in range(n):
        x, y = map(int, input().split())
        pts.append((x, y))
    pts = sorted(set(pts))
    if len(pts) <= 2:
        hull = pts
    else:
        lower = []
        for p in pts:
            while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
                lower.pop()
            lower.append(p)
        upper = []
        for p in reversed(pts):
            while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
                upper.pop()
            upper.append(p)
        hull = lower[:-1] + upper[:-1]
    out.append(str(len(hull)))
    for x, y in hull:
        out.append(f"{x} {y}")
print("\n".join(out))
