import sys
from collections import defaultdict

input = sys.stdin.readline
n, m = map(int, input().split())
adj = defaultdict(list)
for _ in range(m):
    a, b = map(int, input().split())
    adj[a].append(b)
    adj[b].append(a)
seen = set()
comps = 0
for s in range(n):
    if s in seen:
        continue
    comps += 1
    stack = [s]
    seen.add(s)
    while stack:
        v = stack.pop()
        for to in adj[v]:
            if to not in seen:
                seen.add(to)
                stack.append(to)
print(comps)
print(sorted((k, sorted(v)) for k, v in adj.items()))
