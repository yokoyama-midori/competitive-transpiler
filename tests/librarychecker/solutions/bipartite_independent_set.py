# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/bipartite_independent_set
import sys
from collections import deque

input = sys.stdin.readline

left, right, m = map(int, input().split())
adj = [[] for _ in range(left)]
for _ in range(m):
    a, b = map(int, input().split())
    adj[a].append(b)

# Hopcroft-Karp maximum bipartite matching
match_l = [-1] * left
match_r = [-1] * right
dist = [0] * left


def bfs():
    queue = deque()
    for u in range(left):
        if match_l[u] == -1:
            dist[u] = 0
            queue.append(u)
        else:
            dist[u] = -1
    found = False
    while queue:
        u = queue.popleft()
        for v in adj[u]:
            w = match_r[v]
            if w == -1:
                found = True
            elif dist[w] == -1:
                dist[w] = dist[u] + 1
                queue.append(w)
    return found


while bfs():
    it = [0] * left
    for s in range(left):
        if match_l[s] != -1:
            continue
        stack = [s]
        path = []
        while stack:
            u = stack[-1]
            if it[u] < len(adj[u]):
                v = adj[u][it[u]]
                it[u] += 1
                w = match_r[v]
                if w == -1:
                    path.append(v)
                    for i in range(len(stack)):
                        match_l[stack[i]] = path[i]
                        match_r[path[i]] = stack[i]
                    stack = []
                elif dist[w] == dist[u] + 1:
                    path.append(v)
                    stack.append(w)
            else:
                dist[u] = -1
                stack.pop()
                if path:
                    path.pop()

# Koenig's theorem: the minimum vertex cover is
# (left vertices not reachable by alternating paths) union (right vertices reachable).
# The maximum independent set is its complement.
reach_l = [False] * left
reach_r = [False] * right
queue = deque()
for u in range(left):
    if match_l[u] == -1:
        reach_l[u] = True
        queue.append(u)
while queue:
    u = queue.popleft()
    for v in adj[u]:
        if match_l[u] == v:
            continue
        if not reach_r[v]:
            reach_r[v] = True
            w = match_r[v]
            if w != -1 and not reach_l[w]:
                reach_l[w] = True
                queue.append(w)

answer = [u for u in range(left) if reach_l[u]]
answer += [left + v for v in range(right) if not reach_r[v]]
print(len(answer))
print(*answer)
