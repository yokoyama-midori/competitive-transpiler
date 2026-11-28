# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/vertex_get_range_contour_add_on_tree
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))

# 重心分解。anc[v] は、v の祖先の重心（自分自身を含む）の列で、外側から順に (重心, 距離)
adj = [[] for _ in range(n)]
for _ in range(n - 1):
    u, v = map(int, input().split())
    adj[u].append(v)
    adj[v].append(u)
removed = [False] * n
anc = [[] for _ in range(n)]
max_dist = [0] * n  # 重心 c の成分での、c からの最大距離
max_dist_parent = [0] * n  # 重心 c の成分での、c の親の重心からの最大距離
parent = [-1] * n
size = [0] * n
stack = [0]
while stack:
    root = stack.pop()
    comp = [root]
    parent[root] = -1
    for v in comp:
        for w in adj[v]:
            if w != parent[v] and not removed[w]:
                parent[w] = v
                comp.append(w)
    total = len(comp)
    for v in comp:
        size[v] = 1
    for v in reversed(comp):
        if parent[v] != -1:
            size[parent[v]] += size[v]
    centroid = root
    for v in comp:
        biggest = total - size[v]
        for w in adj[v]:
            if w != parent[v] and not removed[w] and size[w] > biggest:
                biggest = size[w]
        if biggest * 2 <= total:
            centroid = v
            break
    # centroid から、成分の各頂点への距離
    dist = {centroid: 0}
    order = [centroid]
    prev = {centroid: -1}
    for v in order:
        for w in adj[v]:
            if w != prev[v] and not removed[w]:
                prev[w] = v
                dist[w] = dist[v] + 1
                order.append(w)
    far = 0
    for v in order:
        anc[v].append((centroid, dist[v]))
        if dist[v] > far:
            far = dist[v]
    max_dist[centroid] = far
    removed[centroid] = True
    for w in adj[centroid]:
        if not removed[w]:
            stack.append(w)
# 子の重心の成分での、親の重心からの最大距離
for v in range(n):
    chain = anc[v]
    for i in range(1, len(chain)):
        c = chain[i][0]
        if chain[i - 1][1] > max_dist_parent[c]:
            max_dist_parent[c] = chain[i - 1][1]
bit_c = [[0] * (max_dist[c] + 2) for c in range(n)]
bit_p = [[0] * (max_dist_parent[c] + 2) for c in range(n)]


def bit_add(bit, i, x):
    i += 1
    size = len(bit)
    while i < size:
        bit[i] += x
        i += i & -i


def bit_point(bit, i):
    # 距離 i の位置の値（差分の接頭辞和）
    s = 0
    i += 1
    if i > len(bit) - 1:
        i = len(bit) - 1
    while i > 0:
        s += bit[i]
        i -= i & -i
    return s


def bit_range_add(bit, lo, hi, x):
    if lo < 0:
        lo = 0
    if hi > len(bit) - 1:
        hi = len(bit) - 1
    if hi <= lo:
        return
    bit_add(bit, lo, x)
    bit_add(bit, hi, -x)


out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        p = int(t[1])
        l = int(t[2])
        r = int(t[3])
        x = int(t[4])
        chain = anc[p]
        for i in range(len(chain)):
            c, d = chain[i]
            bit_range_add(bit_c[c], l - d, r - d, x)
            if i + 1 < len(chain):
                child = chain[i + 1][0]
                bit_range_add(bit_p[child], l - d, r - d, -x)
    else:
        v = int(t[1])
        chain = anc[v]
        res = a[v]
        for i in range(len(chain)):
            c, d = chain[i]
            res += bit_point(bit_c[c], d)
            if i > 0:
                res += bit_point(bit_p[c], chain[i - 1][1])
        out.append(res)
print("\n".join(map(str, out)))
