# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/chordal_graph_recognition
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
adj = [[] for _ in range(n)]
for _ in range(m):
    a, b = map(int, input().split())
    adj[a].append(b)
    adj[b].append(a)

# 最大濃度探索。訪問済みの隣接頂点の数が最大の頂点を、次に訪れる
weight = [0] * n
visited = [False] * n
buckets = [[] for _ in range(n + 2)]
buckets[0] = list(range(n))
cur = 0
order = []
for _ in range(n):
    while True:
        while cur > 0 and not buckets[cur]:
            cur -= 1
        v = buckets[cur].pop()
        if visited[v] or weight[v] != cur:
            if not buckets[cur] and cur > 0:
                cur -= 1
            continue
        break
    visited[v] = True
    order.append(v)
    for w in adj[v]:
        if not visited[w]:
            weight[w] += 1
            buckets[weight[w]].append(w)
    cur += 1
    if cur > n:
        cur = n
# 訪問順の逆が、完全消去順序の候補
peo = order[::-1]
pos = [0] * n
for i, v in enumerate(peo):
    pos[v] = i
neighbors = [set(adj[v]) for v in range(n)]

bad = None
for v in range(n):
    later = [w for w in adj[v] if pos[w] > pos[v]]
    if len(later) <= 1:
        continue
    parent = later[0]
    for w in later:
        if pos[w] < pos[parent]:
            parent = w
    for w in later:
        if w != parent and w not in neighbors[parent]:
            bad = (v, parent, w)
            break
    if bad is not None:
        break

if bad is None:
    print("YES")
    print(*peo)
else:
    v, p, w = bad
    # v の隣接頂点（p と w を除く）を使わずに、p から w への最短路を探す。これと v で、弦のない閉路になる
    blocked = [False] * n
    blocked[v] = True
    for x in adj[v]:
        if x != p and x != w:
            blocked[x] = True
    prev = [-1] * n
    seen = [False] * n
    seen[p] = True
    queue = [p]
    for x in queue:
        if x == w:
            break
        for y in adj[x]:
            if not seen[y] and not blocked[y]:
                seen[y] = True
                prev[y] = x
                queue.append(y)
    path = []
    x = w
    while x != -1:
        path.append(x)
        x = prev[x]
    path.reverse()
    cycle = [v] + path
    print("NO")
    print(len(cycle))
    print(*cycle)
