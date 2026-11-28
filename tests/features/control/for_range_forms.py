for i in range(3):
    print(i, end=" ")
print()
for i in range(2, 6):
    print(i, end=" ")
print()
for i in range(10, 0, -3):
    print(i, end=" ")
print()
for i in range(0, 10, 4):
    print(i, end=" ")
print()
for i in range(5, 0):
    print("never", i)
for i in range(0):
    print("never", i)
for i in range(-3):
    print("never", i)
for i in range(5, -5, -3):
    print(i, end=" ")
print()
for i in range(-3, 3):
    print(i, end=" ")
print()
for i in range(3, 3):
    print("never")
for i in range(0, 100, 1000):
    print(i)
xs = [10, 20, 30]
for i in range(len(xs)):
    print(i, xs[i])
for i in range(len(xs) - 1, -1, -1):
    print(i, xs[i], end=";")
print()
n = 4
total = 0
for i in range(n):
    for j in range(i, n):
        total += i * j
print(total)
for i in range(1, 4):
    for j in range(1, 4):
        print(i * j, end=" ")
    print()
