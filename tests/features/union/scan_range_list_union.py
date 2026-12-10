data = [10, 20, 30, 40]
idx = int(input()) if False else 1
if idx == 0:
    scan = range(0, 2)
else:
    scan = list(range(0, idx)) + list(range(idx + 1, 3))
for i in scan:
    print(i, data[i])
