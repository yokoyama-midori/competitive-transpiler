xs = [5, 3, 8, 1, 9]
best = None
for x in xs:
    if best is None or x < best:
        best = x
print(best)
worst = None
for x in xs:
    if worst is not None and x <= worst:
        continue
    worst = x
print(worst, best + 1, worst * 2)
total = None
for x in xs:
    total = x if total is None else total + x
print(total)
