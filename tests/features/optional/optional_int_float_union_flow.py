# None, int, and float flowing through returns and assignments keep all three types
def value(kind):
    if kind == 0:
        return None
    if kind == 1:
        return 2
    return 1.5

for kind in range(3):
    print(value(kind))

x = None
for kind in (0, 1):
    if kind == 0:
        x = 2
    else:
        x = 1.5
    print(x)
