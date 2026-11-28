# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/range_linear_add_range_min
import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
q = int(data[1])
a = [int(data[2 + i]) for i in range(n)]
pos = 2 + n

S = 320
nb = (n + S - 1) // S
db = [0] * nb  # ブロックに、まだ反映していない加算: a[i] に db * i + dc
dc = [0] * nb
hull = [[] for _ in range(nb)]  # 点 (i, a[i]) の、下側の凸包（添字の列）
ptr = [0] * nb


def build(b):
    lo = b * S
    hi = min(n, lo + S)
    h = []
    for i in range(lo, hi):
        while len(h) >= 2:
            x1 = h[-2]
            x2 = h[-1]
            # 点 x2 が、x1 と i を結ぶ線分の上側にあるなら、取り除く
            if (x2 - x1) * (a[i] - a[x1]) - (a[x2] - a[x1]) * (i - x1) <= 0:
                h.pop()
            else:
                break
        h.append(i)
    hull[b] = h
    ptr[b] = 0


def block_min(b):
    h = hull[b]
    d = db[b]
    p = ptr[b]
    last = len(h) - 1
    cur = a[h[p]] + d * h[p]
    while p < last and a[h[p + 1]] + d * h[p + 1] <= cur:
        p += 1
        cur = a[h[p]] + d * h[p]
    while p > 0 and a[h[p - 1]] + d * h[p - 1] <= cur:
        p -= 1
        cur = a[h[p]] + d * h[p]
    ptr[b] = p
    return cur + dc[b]


def push(b):
    if db[b] != 0 or dc[b] != 0:
        lo = b * S
        hi = min(n, lo + S)
        d = db[b]
        c = dc[b]
        for i in range(lo, hi):
            a[i] += d * i + c
        db[b] = 0
        dc[b] = 0


for b in range(nb):
    build(b)

out = []
for _ in range(q):
    t = int(data[pos])
    l = int(data[pos + 1])
    r = int(data[pos + 2])
    bl = l // S
    br = (r - 1) // S
    if t == 0:
        bb = int(data[pos + 3])
        cc = int(data[pos + 4])
        pos += 5
        if bl == br:
            push(bl)
            for i in range(l, r):
                a[i] += bb * i + cc
            build(bl)
        else:
            push(bl)
            for i in range(l, (bl + 1) * S):
                a[i] += bb * i + cc
            build(bl)
            for b in range(bl + 1, br):
                db[b] += bb
                dc[b] += cc
            push(br)
            for i in range(br * S, r):
                a[i] += bb * i + cc
            build(br)
    else:
        pos += 3
        best = 1 << 62
        if bl == br:
            d = db[bl]
            c = dc[bl]
            for i in range(l, r):
                v = a[i] + d * i + c
                if v < best:
                    best = v
        else:
            d = db[bl]
            c = dc[bl]
            for i in range(l, (bl + 1) * S):
                v = a[i] + d * i + c
                if v < best:
                    best = v
            for b in range(bl + 1, br):
                v = block_min(b)
                if v < best:
                    best = v
            d = db[br]
            c = dc[br]
            for i in range(br * S, r):
                v = a[i] + d * i + c
                if v < best:
                    best = v
        out.append(best)
print("\n".join(map(str, out)))
