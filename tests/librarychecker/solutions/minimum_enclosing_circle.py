# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/minimum_enclosing_circle
import random
import sys

input = sys.stdin.readline

n = int(input())
pts = []
for _ in range(n):
    x, y = map(int, input().split())
    pts.append((x, y))


# 円は、境界を決める点の列（1、2、3 個）で表す。判定は、整数だけで行う
def in_circle3(a, b, c, d):
    # 3 点 a, b, c を通る円の、内側または円周上に d があるか（a, b, c は、一直線上にない）
    ax = a[0] - d[0]
    ay = a[1] - d[1]
    bx = b[0] - d[0]
    by = b[1] - d[1]
    cx = c[0] - d[0]
    cy = c[1] - d[1]
    det = (
        (ax * ax + ay * ay) * (bx * cy - cx * by)
        - (bx * bx + by * by) * (ax * cy - cx * ay)
        + (cx * cx + cy * cy) * (ax * by - bx * ay)
    )
    orient = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if orient < 0:
        det = -det
    return det >= 0


def on_circle3(a, b, c, d):
    ax = a[0] - d[0]
    ay = a[1] - d[1]
    bx = b[0] - d[0]
    by = b[1] - d[1]
    cx = c[0] - d[0]
    cy = c[1] - d[1]
    det = (
        (ax * ax + ay * ay) * (bx * cy - cx * by)
        - (bx * bx + by * by) * (ax * cy - cx * ay)
        + (cx * cx + cy * cy) * (ax * by - bx * ay)
    )
    return det == 0


def inside(circle, p):
    k = len(circle)
    if k == 1:
        return circle[0] == p
    if k == 2:
        a, b = circle
        return (p[0] - a[0]) * (p[0] - b[0]) + (p[1] - a[1]) * (p[1] - b[1]) <= 0
    return in_circle3(circle[0], circle[1], circle[2], p)


def on_boundary(circle, p):
    k = len(circle)
    if k == 1:
        return circle[0] == p
    if k == 2:
        a, b = circle
        return (p[0] - a[0]) * (p[0] - b[0]) + (p[1] - a[1]) * (p[1] - b[1]) == 0
    return on_circle3(circle[0], circle[1], circle[2], p)


order = pts[:]
random.shuffle(order)
circle = [order[0]]
for i in range(1, n):
    if inside(circle, order[i]):
        continue
    circle = [order[i]]
    for j in range(i):
        if inside(circle, order[j]):
            continue
        circle = [order[i], order[j]]
        for k in range(j):
            if inside(circle, order[k]):
                continue
            circle = [order[i], order[j], order[k]]
print("".join("1" if on_boundary(circle, p) else "0" for p in pts))
