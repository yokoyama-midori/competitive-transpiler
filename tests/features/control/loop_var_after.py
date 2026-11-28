for i in range(5):
    pass
print(i)
for c in "abc":
    pass
print(c)
for x in [10, 20, 30]:
    if x == 20:
        break
print(x)
for a, b in [(1, "x"), (2, "y")]:
    pass
print(a, b)
for k, v in enumerate([5, 6, 7]):
    pass
print(k, v)
total = 0
for i in range(3):
    total += i
    last = i
print(total, last, i)
