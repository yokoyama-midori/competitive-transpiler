from itertools import count, islice

print(list(islice(count(), 5)))
print(list(islice(count(3), 4)))
print(list(islice(count(2, 3), 4)))
print(list(islice(count(start=10, step=-2), 4)))
print(list(islice(count(0.5, 0.25), 3)))
print(list(islice(count(2.0, step=0.5), 3)))
print(list(islice(count(0.5), 3)))
c = count(7)
print(next(c), next(c), next(c))
for x in count(4):
    print(x, end=" ")
    if x == 6:
        break
print()
print(list(zip(count(1), "abc")))
print(list(islice(count(True), 3)))
print(list(islice(count(1, True), 3)))
