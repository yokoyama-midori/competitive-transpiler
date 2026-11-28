# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/bipartitematching
import sys
from collections import deque

input = sys.stdin.readline

left, right, m = map(int, input().split())
adj = [[] for _ in range(left)]
for _ in range(m):
    a, b = map(int, input().split())
    adj[a].append(b)

# Hopcroft-Karp 法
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
                    # 増加パスが見つかった。スタックの頂点と辺を、順にたどって更新する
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

pairs = [(u, match_l[u]) for u in range(left) if match_l[u] != -1]
print(len(pairs))
for u, v in pairs:
    print(u, v)
