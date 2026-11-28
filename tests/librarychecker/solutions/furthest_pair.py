# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/furthest_pair
import sys

input = sys.stdin.readline

def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def dist2(a, b):
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return dx * dx + dy * dy


t = int(input())
out = []
for _ in range(t):
    n = int(input())
    pts = []
    for i in range(n):
        x, y = map(int, input().split())
        pts.append((x, y, i))
    pts.sort()
    # 同じ座標の点は、最初の 1 つだけを凸包に使う。全部が同じ座標なら、先頭の 2 点を答える
    uniq = []
    for p in pts:
        if not uniq or (uniq[-1][0], uniq[-1][1]) != (p[0], p[1]):
            uniq.append(p)
    if len(uniq) == 1:
        out.append(f"{pts[0][2]} {pts[1][2]}")
        continue
    if len(uniq) == 2:
        out.append(f"{uniq[0][2]} {uniq[1][2]}")
        continue
    lower = []
    for p in uniq:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(uniq):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hull = lower[:-1] + upper[:-1]
    h = len(hull)
    if h == 2:
        out.append(f"{hull[0][2]} {hull[1][2]}")
        continue
    # 回転するキャリパー法
    best = -1
    bi = bj = 0
    j = 1
    for i in range(h):
        ni = (i + 1) % h
        while cross((0, 0), (hull[ni][0] - hull[i][0], hull[ni][1] - hull[i][1]),
                    (hull[(j + 1) % h][0] - hull[j][0], hull[(j + 1) % h][1] - hull[j][1])) > 0:
            j = (j + 1) % h
        for a, b in ((i, j), (ni, j)):
            d = dist2(hull[a], hull[b])
            if d > best:
                best = d
                bi = hull[a][2]
                bj = hull[b][2]
    out.append(f"{bi} {bj}")
print("\n".join(out))
