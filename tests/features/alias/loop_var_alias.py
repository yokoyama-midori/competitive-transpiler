rows = [[1], [2]]
for r in rows:
    r.append(0)
print(rows)
for r in rows:
    r = [9]
print(rows)
d = {"a": [1]}
for k, v in d.items():
    v.append(2)
print(d)
