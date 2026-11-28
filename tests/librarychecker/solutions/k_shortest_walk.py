# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/k_shortest_walk
import sys

input = sys.stdin.readline

import heapq
import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
m = int(data[1])
s = int(data[2])
t = int(data[3])
k = int(data[4])
ea = [0] * m
eb = [0] * m
ec = [0] * m
radj = [[] for _ in range(n)]  # 逆向きの辺: radj[b] に (a, c, 辺の番号)
for i in range(m):
    ea[i] = int(data[5 + 3 * i])
    eb[i] = int(data[6 + 3 * i])
    ec[i] = int(data[7 + 3 * i])
    radj[eb[i]].append((ea[i], ec[i], i))

INF = 1 << 60
dist = [INF] * n
nxt = [-1] * n  # 最短路木で、v から出る辺
dist[t] = 0
pq = [(0, t)]
order = []  # 確定した順
done = [False] * n
while pq:
    d, v = heapq.heappop(pq)
    if done[v]:
        continue
    done[v] = True
    order.append(v)
    for a, c, e in radj[v]:
        nd = d + c
        if nd < dist[a]:
            dist[a] = nd
            nxt[a] = e
            heapq.heappush(pq, (nd, a))

if dist[s] == INF:
    print("\n".join(["-1"] * k))
    sys.exit()

# 持続的な左偏ヒープ。節点は、最短路木にない辺（迂回する辺）で、key はその辺で増える長さ
key = [0]
lc = [0]
rc = [0]
rnk = [0]
tgt = [0]  # 辺の行き先の頂点


def new_node(kv, l, r, rk, tv):
    key.append(kv)
    lc.append(l)
    rc.append(r)
    rnk.append(rk)
    tgt.append(tv)
    return len(key) - 1


def merge(a, b):
    # a, b を、変更せずに併合し、新しい根を返す
    if a == 0:
        return b
    if b == 0:
        return a
    if key[a] > key[b]:
        a, b = b, a
    r = merge(rc[a], b)
    l = lc[a]
    if rnk[l] < rnk[r]:
        l, r = r, l
    return new_node(key[a], l, r, rnk[r] + 1, tgt[a])


own = [0] * n
for e in range(m):
    a = ea[e]
    b = eb[e]
    if dist[a] == INF or dist[b] == INF or nxt[a] == e:
        continue
    own[a] = merge(own[a], new_node(ec[e] + dist[b] - dist[a], 0, 0, 1, b))

final = [0] * n
for v in order:
    if v == t:
        final[v] = own[v]
    else:
        final[v] = merge(own[v], final[eb[nxt[v]]])

out = [dist[s]]
cand = []
if final[s]:
    heapq.heappush(cand, (dist[s] + key[final[s]], final[s]))
while len(out) < k and cand:
    cost, x = heapq.heappop(cand)
    out.append(cost)
    if lc[x]:
        heapq.heappush(cand, (cost - key[x] + key[lc[x]], lc[x]))
    if rc[x]:
        heapq.heappush(cand, (cost - key[x] + key[rc[x]], rc[x]))
    f = final[tgt[x]]
    if f:
        heapq.heappush(cand, (cost + key[f], f))
while len(out) < k:
    out.append(-1)
print("\n".join(map(str, out)))
