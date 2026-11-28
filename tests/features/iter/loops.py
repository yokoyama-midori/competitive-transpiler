# for ループの反復対象: range / list / str / enumerate / zip / reversed
for i, c in enumerate("abc"):
    print(i, c)
for i, v in enumerate([10, 20], 1):
    print(i, v)
for a, b in zip([1, 2, 3], ["x", "y"]):
    print(a, b)
for i in range(10, 0, -3):
    print(i, end=" ")
print()
for i in range(5, 0):
    print("never")
for x in reversed([1, 2, 3]):
    print(x, end=",")
print()
xs = [1, 2, 3]
for x in xs:
    if x == 2:
        xs.append(4)
    print(x, end=" ")
print()
n = 0
for _ in range(3):
    n += 1
print(n)
for p, q, r in zip([1, 2], [3, 4], [5, 6]):
    print(p + q + r)
