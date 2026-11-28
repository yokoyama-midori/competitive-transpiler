# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/convex_layers
import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
xs = [int(data[1 + 2 * i]) for i in range(n)]
ys = [int(data[2 + 2 * i]) for i in range(n)]
# (x, y) の昇順に並べる。位置 j は、並べたあとの番号
order = sorted(range(n), key=lambda i: (xs[i], ys[i]))
px = [xs[i] for i in order]
py = [ys[i] for i in order]


def boundary(pl):
    # 位置の列 pl（(x, y) の昇順）の点の凸包の、辺上も含む境界の点（昇順で、重複なし）
    m = len(pl)
    if m <= 2:
        return pl[:]
    x_min = px[pl[0]]
    x_max = px[pl[m - 1]]
    lo = []
    for j in pl:
        if len(lo) > 0 and px[lo[-1]] == px[j]:
            continue
        while len(lo) >= 2:
            a = lo[-2]
            b = lo[-1]
            if (px[b] - px[a]) * (py[j] - py[a]) - (py[b] - py[a]) * (px[j] - px[a]) < 0:
                lo.pop()
            else:
                break
        lo.append(j)
    up = []
    for t in range(m - 1, -1, -1):
        j = pl[t]
        if len(up) > 0 and px[up[-1]] == px[j]:
            continue
        while len(up) >= 2:
            a = up[-2]
            b = up[-1]
            if (px[b] - px[a]) * (py[j] - py[a]) - (py[b] - py[a]) * (px[j] - px[a]) < 0:
                up.pop()
            else:
                break
        up.append(j)
    mark = {}
    for j in lo:
        mark[j] = 1
    for j in up:
        mark[j] = 1
    t = 0
    while t < m and px[pl[t]] == x_min:
        mark[pl[t]] = 1
        t += 1
    t = m - 1
    while t >= 0 and px[pl[t]] == x_max:
        mark[pl[t]] = 1
        t -= 1
    res = []
    for j in pl:
        if j in mark:
            res.append(j)
    return res


B = 512
num_blocks = (n + B - 1) // B
alive = [True] * n
cand = []
for b in range(num_blocks):
    lo_pos = b * B
    hi_pos = min(n, lo_pos + B)
    cand.append(boundary(list(range(lo_pos, hi_pos))))
layer = [0] * n
remaining = n
k = 0
while remaining > 0:
    k += 1
    allc = []
    for b in range(num_blocks):
        for j in cand[b]:
            allc.append(j)
    bd = boundary(allc)
    dirty = {}
    for j in bd:
        alive[j] = False
        layer[order[j]] = k
        dirty[j // B] = 1
    remaining -= len(bd)
    for b in dirty:
        lo_pos = b * B
        hi_pos = min(n, lo_pos + B)
        pl = []
        for j in range(lo_pos, hi_pos):
            if alive[j]:
                pl.append(j)
        cand[b] = boundary(pl)
print("\n".join(map(str, layer)))
