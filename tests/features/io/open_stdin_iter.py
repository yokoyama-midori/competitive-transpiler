total = 0
for line in open(0):
    parts = line.split()
    total += sum(map(int, parts))
    print(len(line), parts)
print(total)
