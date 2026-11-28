pairs = [(3, "c"), (1, "a"), (2, "b")]
pairs.sort()
print(pairs)
for n, s in pairs:
    print(n, s)
print([n for n, s in pairs], [s for n, s in pairs])
print(pairs[0], pairs[-1][1], pairs[1][0])
pairs.append((0, "z"))
print(len(pairs), min(pairs), max(pairs))
coords = [(0, 0), (1, 2), (3, 4)]
print(sum([x + y for x, y in coords]), (1, 2) in coords, coords.index((3, 4)))
lookup = {}
for x, y in coords:
    lookup[(x, y)] = x * y
print(lookup)
