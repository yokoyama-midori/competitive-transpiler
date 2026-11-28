# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/count_points_in_triangle
import sys

input = sys.stdin.readline

import random
import sys

data = sys.stdin.buffer.read().split()
pos = 0
n = int(data[pos])
pos += 1
ax = [0] * n
ay = [0] * n
for i in range(n):
    ax[i] = int(data[pos])
    ay[i] = int(data[pos + 1])
    pos += 2
m = int(data[pos])
pos += 1
bx = [0] * m
by = [0] * m
for i in range(m):
    bx[i] = int(data[pos])
    by[i] = int(data[pos + 1])
    pos += 2
q = int(data[pos])
pos += 1

# 点を、重複を除いて集める
uid = {}
ux = []
uy = []
a_id = [0] * n
for i in range(n):
    key = (ax[i], ay[i])
    if key not in uid:
        uid[key] = len(ux)
        ux.append(ax[i])
        uy.append(ay[i])
    a_id[i] = uid[key]
u = len(ux)
dup = [0] * u  # 頂点と同じ位置にある B の点の数
for k in range(m):
    key = (bx[k], by[k])
    if key in uid:
        dup[uid[key]] += 1
everything = {}
for i in range(n):
    everything[(ax[i], ay[i])] = 1
for k in range(m):
    everything[(bx[k], by[k])] = 1
px = [key[0] for key in everything]
py = [key[1] for key in everything]
total = len(px)

# 基準点 O を、すべての点の左に取る。O と 2 つの異なる点が、同じ直線に乗らないようにする
ox = -1000000001
oy = 0
while True:
    oy = random.randint(-1000000000, 1000000000)
    ok = True
    for i in range(total):
        dxi = px[i] - ox
        dyi = py[i] - oy
        for j in range(i):
            if dxi * (py[j] - oy) - dyi * (px[j] - ox) == 0:
                ok = False
                break
        if not ok:
            break
    if ok:
        break

# 一意な A の点を、O から見た角度の順に並べる
rank = [0] * u
for i in range(u):
    r = 0
    for j in range(u):
        if (ux[j] - ox) * (uy[i] - oy) - (uy[j] - oy) * (ux[i] - ox) > 0:
            r += 1
    rank[i] = r
order = [0] * u
for i in range(u):
    order[rank[i]] = i
sx = [ux[order[r]] for r in range(u)]
sy = [uy[order[r]] for r in range(u)]
sdup = [dup[order[r]] for r in range(u)]

# left[r][k]: O から A_r への半直線の、左側に B_k があるか
left = []
for r in range(u):
    row = [False] * m
    for k in range(m):
        row[k] = (sx[r] - ox) * (by[k] - oy) - (sy[r] - oy) * (bx[k] - ox) > 0
    left.append(row)

# cnt[r][s]（r < s）: 三角形 O, A_r, A_s の内部（辺は含まない）にある B の点の数
# on_seg[r][s]: 線分 A_r A_s の上（端点を除く）にある B の点の数
cnt = [[0] * u for _ in range(u)]
on_seg = [[0] * u for _ in range(u)]
for r in range(u):
    lr = left[r]
    for s in range(r + 1, u):
        ls = left[s]
        dx = sx[s] - sx[r]
        dy = sy[s] - sy[r]
        c = 0
        e = 0
        for k in range(m):
            if lr[k] and not ls[k]:
                cr = dx * (by[k] - sy[r]) - dy * (bx[k] - sx[r])
                if cr > 0:
                    c += 1
                elif cr == 0 and (bx[k] != sx[s] or by[k] != sy[s]):
                    e += 1
        cnt[r][s] = c
        on_seg[r][s] = e


def inside(r, s, x, y):
    # r < s のとき、点 (x, y) が、三角形 O, A_r, A_s の内部にあるか
    if (sx[r] - ox) * (y - oy) - (sy[r] - oy) * (x - ox) <= 0:
        return False
    if (sx[s] - ox) * (y - oy) - (sy[s] - oy) * (x - ox) >= 0:
        return False
    return (sx[s] - sx[r]) * (y - sy[r]) - (sy[s] - sy[r]) * (x - sx[r]) > 0


out = []
for _ in range(q):
    a = a_id[int(data[pos])]
    b = a_id[int(data[pos + 1])]
    c = a_id[int(data[pos + 2])]
    pos += 3
    if (ux[b] - ux[a]) * (uy[c] - uy[a]) - (uy[b] - uy[a]) * (ux[c] - ux[a]) == 0:
        out.append(0)  # 3 点が一直線に並ぶときは、内部がない
        continue
    ra = rank[a]
    rb = rank[b]
    rc = rank[c]
    # 符号つきの和。(ra, rb) の組は、小さいほうが先
    total_signed = 0
    orient = 1  # (a, b, c) の順が、反時計回りなら 1
    if (ux[b] - ux[a]) * (uy[c] - uy[a]) - (uy[b] - uy[a]) * (ux[c] - ux[a]) < 0:
        orient = -1
    for (r1, r2, r3) in ((ra, rb, rc), (rb, rc, ra), (rc, ra, rb)):
        # 辺 (r1, r2) の項。r3 は、向かい側の頂点
        if r1 < r2:
            sign = 1
            lo = r1
            hi = r2
        else:
            sign = -1
            lo = r2
            hi = r1
        total_signed += sign * cnt[lo][hi]
        # O から見える辺（O と、向かい側の頂点が、辺の反対側にある）の上の点は、余分に数えられる
        cx = sx[r3]
        cy = sy[r3]
        if (sx[hi] - sx[lo]) * (cy - sy[lo]) - (sy[hi] - sy[lo]) * (cx - sx[lo]) < 0:
            total_signed -= orient * on_seg[lo][hi]
        # 頂点 r3 と同じ位置の B の点が、この辺の三角形の内部にあるときは、取り除く
        if sdup[r3] > 0 and inside(lo, hi, sx[r3], sy[r3]):
            total_signed -= sign * sdup[r3]
    out.append(abs(total_signed))
print("\n".join(map(str, out)))
