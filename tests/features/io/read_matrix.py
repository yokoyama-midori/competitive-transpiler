n, m = map(int, input().split())
grid = [list(map(int, input().split())) for _ in range(n)]
print(grid, sum([sum(r) for r in grid]), [max(r) for r in grid])
rows = [input() for _ in range(2)]
print(rows, [len(r) for r in rows], [r.count("#") for r in rows])
cols = [[rows[i][j] for i in range(2)] for j in range(len(rows[0]))]
print(["".join(c) for c in cols])
k = int(input())
pairs = []
for _ in range(k):
    a, b = map(int, input().split())
    pairs.append((a, b))
print(pairs, sorted(pairs), sum([a * b for a, b in pairs]))
