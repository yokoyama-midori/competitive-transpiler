import sys

# next() consumes a map / filter iterator one item at a time
it = map(int, sys.stdin.buffer.read().split())
T = next(it)
for _ in range(T):
    print(next(it) + next(it))

print(next(map(int, "1 2 3".split())), next(filter(lambda x: x > 1, [1, 2, 3])))
a, b = map(int, "5 7".split())
print(a, b)
c, *d = filter(lambda x: x > 0, [-1, 1, 2, 3])
print(c, d)

# map / filter results are one-shot iterators
m = map(int, "1 2 3".split())
print(next(m), list(m), list(m))
z = map(int, "7 8 9".split())
print(list(zip(z, z)), list(z))
f = filter(None, [0, 5, 0, 7])
print(list(f), list(f))

# for loops and other consumers keep working
for i, p in enumerate(map(int, "3 1 4".split()), 1):
    print(i, p, end="; ")
print()
print("\n".join(map(str, [1, 2, 3])))
print(sum(map(int, "1 2 3".split())), sorted(map(int, "3 1 2".split())))
print(list(map(str, map(int, "4 5".split()))))
