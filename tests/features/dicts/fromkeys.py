# dict.fromkeys(iterable, value); every key shares the same value object
d = dict.fromkeys([1, 2, 3], 0)
d[2] += 5
e = dict.fromkeys(range(2), [0])
e[0].append(1)
print(d, dict.fromkeys("abca", 1), e, dict.fromkeys((7, 8), "v"), len(dict.fromkeys([1, 1, 2], None)))
