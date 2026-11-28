d = {}
d[(1, 2)] = "a"
d[(2, 1)] = "b"
d[(1, 2)] = "c"
print(d, len(d), d[(1, 2)], (2, 1) in d, (3, 3) in d)
s = set()
for p in [(0, 0), (1, 1), (0, 0), (1, 0)]:
    s.add(p)
print(sorted(s), len(s))
grid = {}
for r in range(2):
    for c in range(3):
        grid[(r, c)] = r * 10 + c
print(grid, grid[(1, 2)])
tri = {(1, "a", 2.5): 1}
print(tri[(1, "a", 2.5)], (1, "a", 2.5) in tri)
visited = {(0, 0)}
for dx, dy in [(0, 1), (1, 0), (0, -1), (-1, 0)]:
    visited.add((dx, dy))
print(sorted(visited))
