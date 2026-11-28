print([x for x in range(30) if x % 2 == 0 if x % 3 == 0])
print([x for x in range(20) if x > 3 if x < 8 if x != 5])
print([(i, j) for i in range(5) if i % 2 for j in range(5) if j > i])
print([x for x in range(10) if not x % 2 and x > 2 or x == 9])
