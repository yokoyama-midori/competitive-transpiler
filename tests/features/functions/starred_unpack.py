h, *t = (1, 2, 3)
a, *b = (1, 2)
print(h, t, a, b)

*rest, = [7, 8, 9]
print(rest)

print((0, *[1, 2], 3))
print((*[1, 2],))
