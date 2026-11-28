# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/closest_pair
import sys

input = sys.stdin.readline

best = [0, 0, 0]  # 距離の 2 乗、頂点の番号 2 つ


def consider(p, q):
    dx = p[0] - q[0]
    dy = p[1] - q[1]
    d = dx * dx + dy * dy
    if d < best[0]:
        best[0] = d
        best[1] = p[2]
        best[2] = q[2]


def solve(pts, l, r):
    # pts[l:r] を、x 座標で分割して再帰し、戻るときは y 座標の昇順に並べる
    if r - l <= 3:
        for i in range(l, r):
            for j in range(i + 1, r):
                consider(pts[i], pts[j])
        pts[l:r] = sorted(pts[l:r], key=lambda p: p[1])
        return
    mid = (l + r) // 2
    mid_x = pts[mid][0]
    solve(pts, l, mid)
    solve(pts, mid, r)
    merged = sorted(pts[l:r], key=lambda p: p[1])
    pts[l:r] = merged
    strip = []
    for p in merged:
        dx = p[0] - mid_x
        if dx * dx < best[0]:
            for j in range(len(strip) - 1, -1, -1):
                dy = p[1] - strip[j][1]
                if dy * dy >= best[0]:
                    break
                consider(p, strip[j])
            strip.append(p)


t = int(input())
out = []
for _ in range(t):
    n = int(input())
    pts = []
    for i in range(n):
        x, y = map(int, input().split())
        pts.append((x, y, i))
    pts.sort()
    best[0] = 9 * 10**18
    solve(pts, 0, n)
    out.append(f"{best[1]} {best[2]}")
print("\n".join(out))
