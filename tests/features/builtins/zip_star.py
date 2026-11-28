mat = [[1, 2, 3], [4, 5, 6]]
t = list(zip(*mat))
print(t)
print([list(r) for r in zip(*mat)])
print(list(map(list, zip(*mat))))
grid = ["abc", "def", "ghi"]
print(["".join(c) for c in zip(*grid)])
for col in zip(*mat):
    print(col, sum(col), max(col))
