graph = {}
for u, v in [(1, 2), (1, 3), (2, 3), (3, 4)]:
    graph.setdefault(u, []).append(v)
    graph.setdefault(v, []).append(u)
print(graph)
nested = {"a": {"x": 1}, "b": {}}
nested["b"]["y"] = 2
nested["a"]["x"] += 5
nested["c"] = {"z": 0}
print(nested, nested["a"]["x"], len(nested["b"]))
table = {}
for i in range(3):
    table[i] = {}
    for j in range(3):
        table[i][j] = i * j
print(table, table[2][2])
inverted = {}
for k, inner in nested.items():
    for ik, iv in inner.items():
        inverted[ik] = k
print(inverted)
lists = {"a": [1], "b": [2, 3]}
lists["a"].append(10)
print(lists, sum([len(v) for v in lists.values()]))
