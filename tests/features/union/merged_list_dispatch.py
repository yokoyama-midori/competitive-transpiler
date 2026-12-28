rows = [[0, [1]], [1e9, []]]
cost, path = rows.pop(0)
rows.append([cost, path])
print(rows, cost, path)
