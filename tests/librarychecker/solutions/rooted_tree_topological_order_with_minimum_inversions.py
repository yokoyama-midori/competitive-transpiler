# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/rooted_tree_topological_order_with_minimum_inversions
import sys

input = sys.stdin.readline

import heapq

n = int(input())
# N = 1 のときも、親の行は、空行として存在する
parent = [-1] + list(map(int, input().split()))
c = list(map(int, input().split()))
d = list(map(int, input().split()))


class Item:
    # グループの d の和 / c の和が小さいものを先に取り出す（交差して掛けて比べるため、割り算を使わない）
    def __init__(self, dsum, csum, version, node):
        self.dsum = dsum
        self.csum = csum
        self.version = version
        self.node = node

    def __lt__(self, other):
        # d の和も c の和も 0 のグループは、順序が答えに影響しない。最初に連結する（比べる順序が、推移的になるようにする）
        zero_self = self.dsum == 0 and self.csum == 0
        zero_other = other.dsum == 0 and other.csum == 0
        if zero_self or zero_other:
            return zero_self and not zero_other
        return self.dsum * other.csum < other.dsum * self.csum


# 各グループは、根の頂点（先頭の頂点）で表す。グループは、頂点の列（連結リスト）を持つ
group_c = c[:]
group_d = d[:]
head = list(range(n))
tail = list(range(n))
next_vertex = [-1] * n
version = [0] * n
uf = list(range(n))


def find(v):
    while uf[v] != v:
        uf[v] = uf[uf[v]]
        v = uf[v]
    return v


heap = []
for v in range(1, n):
    heapq.heappush(heap, Item(group_d[v], group_c[v], 0, v))
while heap:
    item = heapq.heappop(heap)
    v = item.node
    if find(v) != v or item.version != version[v]:
        continue
    # グループ v を、親の属するグループの末尾に連結する
    p = find(parent[v])
    next_vertex[tail[p]] = head[v]
    tail[p] = tail[v]
    group_c[p] += group_c[v]
    group_d[p] += group_d[v]
    uf[v] = p
    version[p] += 1
    if p != 0:
        heapq.heappush(heap, Item(group_d[p], group_c[p], version[p], p))

order = []
v = head[0]
while v != -1:
    order.append(v)
    v = next_vertex[v]
x = 0
prefix_d = 0
for v in order:
    x += c[v] * prefix_d
    prefix_d += d[v]
print(x)
print(*order)
