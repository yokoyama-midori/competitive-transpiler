# Repetition and insertion retain the same inner list, not a copy.
row = [1]
grid = [row] * 2
grid[0].append("x")
print(row, grid[1])

first = [2]
second = [3]
entries = []
entries.append(first)
entries.insert(0, second)
entries[1].append("y")
second.append(4)
print(first, entries)

left = [5]
right = [6]
lookup = {0: left}
lookup[1] = right
lookup[0].append("a")
lookup[1].append("b")
print(left, right, lookup)

items = [7]
pair = (items, 42)
pair[0].append("z")
print(items, pair)

rows = [[8], [9]]
for current in rows:
    current.append("end")
print(rows)
