# Iterating a union of an empty list and a tuple converts the empty list arm
# without requiring its undecided element type to be convertible.
items = []
p = []
for x in [1, 2]:
    if x > 5:
        items.append(p)
    else:
        p = ((x, x + 1), (x + 2, x + 3), (x + 4, x + 5))
items.append(p)
for item in items:
    for pair in item:
        print(pair)
