for i, x in enumerate(["a", "b", "c"]):
    print(i, x, end="; ")
print()
for i, x in enumerate(["a", "b"], 5):
    print(i, x, end="; ")
print()
for i, x in enumerate(["a", "b"], -1):
    print(i, x, end="; ")
print()
for a, b in zip([1, 2, 3], ["x", "y"]):
    print(a, b, end="; ")
print()
for a, b, c in zip([1, 2], "ab", [1.5, 2.5]):
    print(a, b, c, end="; ")
print()
for a, b in zip("ab", "xyz"):
    print(a + b, end=" ")
print()
for i, (a, b) in enumerate(zip([1, 2], [3, 4])):
    print(i, a, b, end="; ")
print()
for p in enumerate("ab"):
    print(p, end=" ")
print()
for p in zip([1], [2]):
    print(p, end=" ")
print()
e: list[int] = []
for i, x in enumerate(e):
    print("never")
for a, b in zip(e, [1, 2]):
    print("never")
