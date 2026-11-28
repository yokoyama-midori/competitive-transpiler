# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/static_range_mode_query
import sys

input = sys.stdin.readline

from bisect import bisect_left

n, q = map(int, input().split())
a = list(map(int, input().split()))

# 値を座標圧縮し、値ごとの出現位置を持つ
vals = sorted(set(a))
k = len(vals)
index_of = {v: i for i, v in enumerate(vals)}
b = [index_of[x] for x in a]
positions = [[] for _ in range(k)]
rank = [0] * n  # b[i] の出現位置の列の中での、i の番号
for i in range(n):
    rank[i] = len(positions[b[i]])
    positions[b[i]].append(i)

# 平方分割。block_mode[i][j] は、ブロック i から j までの最頻値（の圧縮後の値）と個数
size = max(1, int(n ** 0.5))
nb = (n + size - 1) // size
mode_val = [[0] * nb for _ in range(nb)]
mode_cnt = [[0] * nb for _ in range(nb)]
for i in range(nb):
    cnt = [0] * k
    best = 0
    best_val = 0
    for j in range(i, nb):
        for p in range(j * size, min(n, (j + 1) * size)):
            v = b[p]
            cnt[v] += 1
            if cnt[v] > best or (cnt[v] == best and v < best_val):
                best = cnt[v]
                best_val = v
        mode_val[i][j] = best_val
        mode_cnt[i][j] = best

out = []
for _ in range(q):
    l, r = map(int, input().split())
    bl = (l + size - 1) // size
    br = r // size
    if bl >= br:
        best = 0
        best_val = b[l]
        scan = range(l, r)
    else:
        best = mode_cnt[bl][br - 1]
        best_val = mode_val[bl][br - 1]
        scan = list(range(l, bl * size)) + list(range(br * size, r))
    for i in scan:
        v = b[i]
        pos = positions[v]
        p = rank[i]
        # i を含む位置から、best + 1 個目までが [l, r) に入れば、個数を増やせる
        while p + best < len(pos) and pos[p + best] < r:
            best += 1
            best_val = v
        while p - best >= 0 and pos[p - best] >= l:
            best += 1
            best_val = v
    out.append(f"{vals[best_val]} {best}")
print("\n".join(out))
