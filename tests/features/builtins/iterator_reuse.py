m = map(int, "1 2 3 4".split())
print(list(zip(m, m)))
print(list(m))

f = filter(lambda x: x % 2 == 0, [1, 2, 3, 4])
print(list(f))
print(list(f))
