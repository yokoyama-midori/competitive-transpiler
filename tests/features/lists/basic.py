# list の基本操作。添字は負でもよく、スライスは範囲を切り詰める
a = [3, 1, 4, 1, 5, 9, 2, 6]
print(a, len(a), a[0], a[-1], a[2:5], a[::2], a[::-1], a[-3:], a[:100])
a.append(7)
a.insert(0, 0)
print(a.pop(), a.pop(0), a)
a.extend([8, 8])
print(a.count(8), a.index(4))
b = a
b.append(99)
print(a == b, len(a))
c = a.copy()
c.append(100)
print(len(a), len(c), a < c, a != c)
a.sort()
print(a)
a.sort(reverse=True)
print(a)
print(sorted([5, 2, 9]), sorted([5, 2, 9], reverse=True), list(reversed([1, 2, 3])))
print(3 in a, 1000 in a, [1, 2] + [3], [0] * 3, 2 * [1, 2])
grid = [[0] * 3 for _ in range(2)]
grid[1][2] = 5
print(grid)
rows = [[1, 2], [3, 4]]
rows[0][1] += 10
print(rows, rows[-1][-1])
e: list[int] = []
for i in range(3):
    e.append(i * i)
print(e, len(e), min(e), max(e), sum(e))
f = [1.5, 2.0]
print(f, sum(f))
a[0] = 42
a[-1] = -1
print(a[0], a[-1])
print([1, 2, 3] == [1, 2, 3], [1, 2] < [1, 3], [] == e[:0])
