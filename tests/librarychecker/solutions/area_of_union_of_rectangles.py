# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/area_of_union_of_rectangles
import sys

input = sys.stdin.readline

n = int(input())
events = []
ys = []
for _ in range(n):
    l, d, r, u = map(int, input().split())
    events.append((l, 1, d, u))
    events.append((r, -1, d, u))
    ys.append(d)
    ys.append(u)
events.sort()
ys = sorted(set(ys))
m = len(ys)
index = {y: i for i, y in enumerate(ys)}

# 区間 [ys[i], ys[i + 1]) ごとに、被覆の回数を持つセグメント木。covered[node] は、節点の区間のうち、覆われている長さ
size = 1
while size < max(1, m - 1):
    size *= 2
cover = [0] * (2 * size)
covered = [0] * (2 * size)
width = [0] * (2 * size)
for i in range(m - 1):
    width[size + i] = ys[i + 1] - ys[i]
for i in range(size - 1, 0, -1):
    width[i] = width[2 * i] + width[2 * i + 1]


def update(node, lo, hi, ql, qr, v):
    if qr <= lo or hi <= ql:
        return
    if ql <= lo and hi <= qr:
        cover[node] += v
    else:
        mid = (lo + hi) // 2
        update(2 * node, lo, mid, ql, qr, v)
        update(2 * node + 1, mid, hi, ql, qr, v)
    if cover[node] > 0:
        covered[node] = width[node]
    elif hi - lo == 1:
        covered[node] = 0
    else:
        covered[node] = covered[2 * node] + covered[2 * node + 1]


area = 0
prev_x = 0
for x, v, d, u in events:
    area += covered[1] * (x - prev_x)
    prev_x = x
    update(1, 0, size, index[d], index[u], v)
print(area)
