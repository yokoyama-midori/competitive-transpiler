n = 3
m = [[i * n + j for j in range(n)] for i in range(n)]
print(m)
t = [[m[j][i] for j in range(n)] for i in range(n)]
print(t)
total = 0
for row in m:
    for v in row:
        total += v
print(total, sum([sum(r) for r in m]), [sum(r) for r in m], [max(r) for r in m])
jag = [[1], [2, 3], [], [4, 5, 6]]
print([len(r) for r in jag], sum([len(r) for r in jag]))
flat = []
for r in jag:
    for v in r:
        flat.append(v)
print(flat)
grid = [[0] * 4 for _ in range(3)]
for i in range(3):
    for j in range(4):
        grid[i][j] = i * j
print(grid)
cube = [[[0] * 2 for _ in range(2)] for _ in range(2)]
cube[1][0][1] = 5
print(cube)
diag = [m[i][i] for i in range(n)]
print(diag, m[-1][-1], m[0][-1])
