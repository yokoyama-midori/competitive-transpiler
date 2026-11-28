import copy
from copy import deepcopy

a = [1, 2, 3]
b = copy.copy(a)
b.append(4)
print(a, b)
g = [[1, 2], [3]]
h = copy.copy(g)
h[0].append(9)
k = deepcopy(g)
k[0].append(7)
k[1] = [0]
print(g, h, k)
d = {"x": [1], "y": [2, 3]}
e = copy.deepcopy(d)
e["x"].append(5)
e["z"] = []
f = d.copy()
f["x"].append(6)
print(d, e, f)
s = {(1, 2), (3, 4)}
t = copy.deepcopy(s)
t.add((5, 6))
print(sorted(s), sorted(t))
grid = [[0] * 3 for _ in range(2)]
grid2 = copy.deepcopy(grid)
grid2[1][2] = 8
print(grid, grid2, copy.copy(5), copy.deepcopy("str"), copy.deepcopy((1, [2])))
