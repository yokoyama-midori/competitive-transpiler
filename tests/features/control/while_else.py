i = 0
while i < 5:
    if i == 3:
        break
    i += 1
else:
    print("no break")
print(i)

k = 0
while k < 3:
    k += 1
else:
    print("completed", k)

j = 10
while j < 5:
    j += 1
else:
    print("never entered", j)

m = 0
while True:
    m += 1
    if m > 4:
        break
else:
    print("unreachable")
print(m)
