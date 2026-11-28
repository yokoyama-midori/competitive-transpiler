e = [x for x in range(0)]
print(e, len(e))
f = [[y for y in range(x)] for x in range(4)]
print(f)
g = [(x, [x]) for x in range(2)]
print(g)
h = [x for x in "abc" if x > "z"]
print(h, len(h))
i = {x: x for x in range(0)}
print(i, len(i))
