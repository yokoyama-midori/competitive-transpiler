double = [lambda: m * 2]
total = 0
for i in range(1, 4):
    m = i
    total += double[0]()
print(total)
