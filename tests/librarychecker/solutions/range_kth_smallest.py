# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/range_kth_smallest
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))
vals = sorted(set(a))
m = len(vals)
rank = {v: i for i, v in enumerate(vals)}

# 永続セグメント木。roots[i] は、a[0:i] を入れた木の根
left = [0]
right = [0]
count = [0]
roots = [0]


def insert(prev, lo, hi, pos):
    node = len(count)
    left.append(left[prev])
    right.append(right[prev])
    count.append(count[prev] + 1)
    if hi - lo > 1:
        mid = (lo + hi) // 2
        if pos < mid:
            left[node] = insert(left[prev], lo, mid, pos)
        else:
            right[node] = insert(right[prev], mid, hi, pos)
    return node


for x in a:
    roots.append(insert(roots[-1], 0, m, rank[x]))

out = []
for _ in range(q):
    l, r, k = map(int, input().split())
    u = roots[r]
    v = roots[l]
    lo = 0
    hi = m
    while hi - lo > 1:
        mid = (lo + hi) // 2
        c = count[left[u]] - count[left[v]]
        if k < c:
            u = left[u]
            v = left[v]
            hi = mid
        else:
            k -= c
            u = right[u]
            v = right[v]
            lo = mid
    out.append(vals[lo])
print("\n".join(map(str, out)))
