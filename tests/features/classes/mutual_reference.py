class Graph:
    def __init__(self, n):
        self.n = n
        self.adj = [[] for _ in range(n)]

    def add_edge(self, a, b):
        self.adj[a].append(b)
        self.adj[b].append(a)

    def bfs(self, s):
        dist = [-1] * self.n
        dist[s] = 0
        q = [s]
        for v in q:
            for to in self.adj[v]:
                if dist[to] < 0:
                    dist[to] = dist[v] + 1
                    q.append(to)
        return dist

    def components(self):
        seen = [False] * self.n
        count = 0
        for s in range(self.n):
            if not seen[s]:
                count += 1
                stack = [s]
                seen[s] = True
                while stack:
                    v = stack.pop()
                    for to in self.adj[v]:
                        if not seen[to]:
                            seen[to] = True
                            stack.append(to)
        return count


g = Graph(7)
for a, b in [(0, 1), (1, 2), (2, 3), (4, 5)]:
    g.add_edge(a, b)
print(g.bfs(0), g.components())
