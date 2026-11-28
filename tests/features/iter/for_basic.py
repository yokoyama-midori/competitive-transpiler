for x in [1, 2, 3]:
    print(x, end=" ")
print()
for x in ["a", "b"]:
    print(x, end=" ")
print()
for x in [[1], [2, 3]]:
    print(x, len(x), end="; ")
print()
for x in [(1, 2), (3, 4)]:
    print(x, end=" ")
print()
for x in [1.5, 2.5]:
    print(x * 2, end=" ")
print()
for x in [True, False]:
    print(x, end=" ")
print()
e: list[int] = []
for x in e:
    print("never")
for c in "":
    print("never")
