f = frozenset([1, 1, 2])
print(len(f), 1 in f, 3 in f)
print(f == {1, 2}, f == frozenset([2, 1]), f != {1})

a = set()
a.add(frozenset((1, 2)))
a.add(frozenset((2, 1)))
a.add(frozenset((1, 1, 2)))
print(len(a))
print(frozenset([1, 2]))

s = 0
for x in f:
    s += x
print(s)
