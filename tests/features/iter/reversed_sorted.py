for x in reversed([1, 2, 3]):
    print(x, end=" ")
print()
for x in sorted([3, 1, 2]):
    print(x, end=" ")
print()
for x in sorted([3, 1, 2], reverse=True):
    print(x, end=" ")
print()
for c in sorted("hello"):
    print(c, end="")
print()
for i, x in enumerate(reversed(["a", "b"])):
    print(i, x, end="; ")
print()
for k in sorted({"b": 1, "a": 2}):
    print(k, end=" ")
print()
for x in reversed(sorted({3, 1, 2})):
    print(x, end=" ")
print()
