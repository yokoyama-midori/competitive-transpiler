for i in range(5):
    if i == 1:
        continue
    if i == 4:
        break
    print("outer", i)
    for j in range(5):
        if j == 2:
            continue
        if j == 4:
            break
        print("  inner", i, j)
found = -1
for i in range(2, 50):
    for j in range(2, i):
        if i % j == 0:
            break
    else_flag = True
    if i > 10 and i % 7 == 0:
        found = i
        break
print(found)
n = 0
for a in range(1, 20):
    if a % 3 == 0:
        continue
    for b in range(1, 20):
        if b % 5 == 0:
            continue
        if a * b > 30:
            break
        n += 1
print(n)
