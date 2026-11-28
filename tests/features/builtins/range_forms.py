print(list(range(5)), list(range(2, 7)), list(range(10, 0, -3)), list(range(0)), list(range(5, 5)), list(range(5, 0)))
print(sum(range(100)), max(range(5)), min(range(2, 9)), len(range(3, 30, 4)), sorted(range(5), reverse=True), 3 in range(5), 9 in range(5))
r = list(range(10))
print(r[::2], r[-3:], r[2:5], r.index(7), r.count(3))
print([x * x for x in range(5)], [i for i in range(10, 0, -4)], list(reversed(range(4))))
n = 5
print(list(range(n)), list(range(n, n + 3)), list(range(-n, n, n)), list(range(n - 1, -1, -1)))
