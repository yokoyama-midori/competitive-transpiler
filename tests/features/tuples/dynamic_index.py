rate = (3, 1, 4, 1, 5)
for i in range(5):
    print(rate[i], rate[-1 - i], rate[(i * 3) % 5])
pair = ("a", "b")
flag = len(pair) == 2
print(pair[flag], pair[not flag], (10, 20)[3 > 2], (10, 20)[1 > 2])
grid = ((1, 2), (3, 4))
for i in range(2):
    for j in range(2):
        print(grid[i][j], end=" ")
print()
mixed = (1, "x", 7)
print([mixed[k] for k in range(3)])
x = 5
print((x - 1, x + 1)[x % 2], (x // 2, -x)[x > 3])
