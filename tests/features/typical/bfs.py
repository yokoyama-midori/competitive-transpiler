# dict / set / list を組み合わせた、グラフの幅優先探索
edges = [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (4, 5), (6, 7)]
adj = {}
for u, v in edges:
    adj.setdefault(u, []).append(v)
    adj.setdefault(v, []).append(u)

dist = {0: 0}
queue = [0]
head = 0
while head < len(queue):
    u = queue[head]
    head += 1
    for w in adj[u]:
        if w not in dist:
            dist[w] = dist[u] + 1
            queue.append(w)
print(sorted(dist.items()))

seen = set()
components = 0
for start in sorted(adj):
    if start in seen:
        continue
    components += 1
    stack = [start]
    while stack:
        x = stack.pop()
        if x in seen:
            continue
        seen.add(x)
        for y in adj[x]:
            if y not in seen:
                stack.append(y)
print(components, sorted(seen))
