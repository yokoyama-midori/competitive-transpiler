def find(xs, target):
    for i, x in enumerate(xs):
        if x == target:
            print("found", i)
            break
    else:
        print("not found", target)
    return 0


find([1, 2, 3], 2)
find([1, 2, 3], 9)
find([], 1)

for p in range(2, 30):
    for q in range(2, p):
        if p % q == 0:
            break
    else:
        print(p, end=" ")
print()

n = 0
for i in range(3):
    for j in range(3):
        if j == 2:
            break
    else:
        n += 100
    if i == 1:
        continue
    n += 1
else:
    n += 1000
print(n)

for i in range(3):
    pass
else:
    print("else after", i)
