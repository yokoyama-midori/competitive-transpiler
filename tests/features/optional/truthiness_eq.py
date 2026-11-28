vals = [0, 5, None, 3]
for v in vals:
    print(v, bool(v), not v, v == 0, v == None, v is None, v != 5, [v] == [None])
x = 0
x = None if x == 0 else x
print(x is None, (x or 0) + 1)
y = None
y = 4
print(y and y + 1, (y if y else 0), (y or 9))
