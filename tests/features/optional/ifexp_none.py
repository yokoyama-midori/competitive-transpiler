xs = [3, 0, 7]
out = [x if x > 0 else None for x in xs]
print(out)
y = 5 if len(xs) > 5 else None
z = None if xs else 1.5
print(y, z)
names = ["a", "", "b"]
print([s if s else None for s in names])
