# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/range_chmin_chmax_add_range_sum
import sys

input = sys.stdin.readline

INF = 4 * 10**18

n, q = map(int, input().split())
a = list(map(int, input().split()))

# Segment Tree Beats。各節点は、和、最大値と 2 番目の最大値と最大値の個数、最小値と 2 番目の最小値と最小値の個数、加算の遅延を持つ
size = 1
while size < n:
    size *= 2
total = [0] * (2 * size)
mx = [-INF] * (2 * size)
mx2 = [-INF] * (2 * size)
mxc = [0] * (2 * size)
mn = [INF] * (2 * size)
mn2 = [INF] * (2 * size)
mnc = [0] * (2 * size)
lazy = [0] * (2 * size)
length = [1] * (2 * size)
for i in range(size - 1, 0, -1):
    length[i] = length[2 * i] + length[2 * i + 1]


def pull(x):
    l = 2 * x
    r = 2 * x + 1
    total[x] = total[l] + total[r]
    # 最大値
    if mx[l] > mx[r]:
        mx[x] = mx[l]
        mxc[x] = mxc[l]
        mx2[x] = max(mx2[l], mx[r])
    elif mx[l] < mx[r]:
        mx[x] = mx[r]
        mxc[x] = mxc[r]
        mx2[x] = max(mx[l], mx2[r])
    else:
        mx[x] = mx[l]
        mxc[x] = mxc[l] + mxc[r]
        mx2[x] = max(mx2[l], mx2[r])
    # 最小値
    if mn[l] < mn[r]:
        mn[x] = mn[l]
        mnc[x] = mnc[l]
        mn2[x] = min(mn2[l], mn[r])
    elif mn[l] > mn[r]:
        mn[x] = mn[r]
        mnc[x] = mnc[r]
        mn2[x] = min(mn[l], mn2[r])
    else:
        mn[x] = mn[l]
        mnc[x] = mnc[l] + mnc[r]
        mn2[x] = min(mn2[l], mn2[r])


for i in range(n):
    x = size + i
    total[x] = a[i]
    mx[x] = a[i]
    mn[x] = a[i]
    mxc[x] = 1
    mnc[x] = 1
for i in range(size - 1, 0, -1):
    pull(i)


def apply_add(x, v):
    total[x] += v * length[x]
    mx[x] += v
    mn[x] += v
    if mx2[x] != -INF:
        mx2[x] += v
    if mn2[x] != INF:
        mn2[x] += v
    lazy[x] += v


def apply_chmin(x, v):
    # mx2[x] < v < mx[x] のとき
    total[x] -= (mx[x] - v) * mxc[x]
    if mn[x] == mx[x]:
        mn[x] = v
    elif mn2[x] == mx[x]:
        mn2[x] = v
    mx[x] = v


def apply_chmax(x, v):
    # mn[x] < v < mn2[x] のとき
    total[x] += (v - mn[x]) * mnc[x]
    if mx[x] == mn[x]:
        mx[x] = v
    elif mx2[x] == mn[x]:
        mx2[x] = v
    mn[x] = v


def push(x):
    l = 2 * x
    r = 2 * x + 1
    if lazy[x] != 0:
        apply_add(l, lazy[x])
        apply_add(r, lazy[x])
        lazy[x] = 0
    for c in (l, r):
        if mx[c] > mx[x]:
            apply_chmin(c, mx[x])
        if mn[c] < mn[x]:
            apply_chmax(c, mn[x])


def chmin(x, lo, hi, l, r, v):
    if r <= lo or hi <= l or mx[x] <= v:
        return
    if l <= lo and hi <= r and mx2[x] < v:
        apply_chmin(x, v)
        return
    push(x)
    mid = (lo + hi) // 2
    chmin(2 * x, lo, mid, l, r, v)
    chmin(2 * x + 1, mid, hi, l, r, v)
    pull(x)


def chmax(x, lo, hi, l, r, v):
    if r <= lo or hi <= l or mn[x] >= v:
        return
    if l <= lo and hi <= r and mn2[x] > v:
        apply_chmax(x, v)
        return
    push(x)
    mid = (lo + hi) // 2
    chmax(2 * x, lo, mid, l, r, v)
    chmax(2 * x + 1, mid, hi, l, r, v)
    pull(x)


def add_range(x, lo, hi, l, r, v):
    if r <= lo or hi <= l:
        return
    if l <= lo and hi <= r:
        apply_add(x, v)
        return
    push(x)
    mid = (lo + hi) // 2
    add_range(2 * x, lo, mid, l, r, v)
    add_range(2 * x + 1, mid, hi, l, r, v)
    pull(x)


def sum_range(x, lo, hi, l, r):
    if r <= lo or hi <= l:
        return 0
    if l <= lo and hi <= r:
        return total[x]
    push(x)
    mid = (lo + hi) // 2
    return sum_range(2 * x, lo, mid, l, r) + sum_range(2 * x + 1, mid, hi, l, r)


out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        chmin(1, 0, size, int(t[1]), int(t[2]), int(t[3]))
    elif t[0] == "1":
        chmax(1, 0, size, int(t[1]), int(t[2]), int(t[3]))
    elif t[0] == "2":
        add_range(1, 0, size, int(t[1]), int(t[2]), int(t[3]))
    else:
        out.append(sum_range(1, 0, size, int(t[1]), int(t[2])))
print("\n".join(map(str, out)))
