def update(row):
    if isinstance(row, list):
        row[2] = 7


rows = [0, [[1], [2], 3]]
for item in rows:
    update(item)
empty = [[], [], 0]
update(empty)
print(rows, empty)
