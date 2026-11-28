# 空のコンテナの要素型は、後の使われ方から決まる
adj = [[] for _ in range(4)]
edges = [(0, 1), (0, 2), (1, 3)]
for u, v in edges:
    adj[u].append(v)
    adj[v].append(u)
print(adj)
seen = [False] * 4
order = []
stack = [0]
while stack:
    u = stack.pop()
    if seen[u]:
        continue
    seen[u] = True
    order.append(u)
    for w in adj[u]:
        if not seen[w]:
            stack.append(w)
print(order, seen)
names = []
names.append("b")
names.append("a")
names.sort()
print(names)
dist = [[0] * 3 for _ in range(3)]
for i in range(3):
    for j in range(3):
        dist[i][j] = abs(i - j)
print(dist)
