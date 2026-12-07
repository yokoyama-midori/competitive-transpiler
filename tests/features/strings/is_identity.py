n = 0
for c in list("GCPG"):
    if c is "G":
        n += 1
    elif c is not "C":
        n += 10
print(n)
