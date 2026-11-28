for x in (1, 2, 3):
    print(x, end=" ")
print()
for a, b in ((1, "x"), (2, "y")):
    print(a, b, end="; ")
print()
print(sum((1, 2, 3)), max((4, 9, 2)), min((4, 9, 2)), sorted((3, 1, 2)), list((1, 2)), 2 in (1, 2, 3), 5 in (1, 2), len((1, 2)))
print([x * 2 for x in (1, 2, 3)], any((0, 1)), all((0, 1)))
