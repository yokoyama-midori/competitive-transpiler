n = None
for x in [2, 3]:
    if x == 3:
        n = x
total = 0
for i in range(n):
    total += i
print(total, list(range(n)), len(range(n)), [j * 2 for j in range(n)])
k = None
for x in [5]:
    k = x
for i in range(k - 2, k):
    print(i, end=" ")
print()
