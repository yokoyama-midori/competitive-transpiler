a = tuple([1, 2, 3])
b = tuple("abc")
c = tuple(x * 2 for x in range(3))
d = tuple()
print(a, b, c, d, len(a), a[0], a[-1], a[1:], a + tuple([4]))
print(a == tuple([1, 2, 3]), a < tuple([1, 2, 4]), a != tuple([1]), tuple([5]), tuple([]))
x, y, z = a
print(x, y, z, 2 in a, 9 in a, sorted(tuple([3, 1, 2])), sum(a), max(a), min(a), list(a))
seen = set()
seen.add(tuple([1, 2]))
seen.add(tuple([1, 2]))
seen.add(tuple([2, 1]))
print(len(seen), tuple([1, 2]) in seen, sorted(seen))
memo = {}
memo[tuple(map(int, "3 4".split()))] = "v"
print(memo[tuple([3, 4])], memo.get(tuple([4, 3]), "none"))
for v in tuple([7, 8]):
    print(v, end=" ")
print()
pts = [tuple(map(int, s.split())) for s in ["1 2", "3 4"]]
print(pts, sorted(pts, key=lambda p: -p[0]), tuple([1, 2]) * 2, tuple([1.5, 2.5]))
print(tuple(tuple([i, i + 1]) for i in range(2)))
