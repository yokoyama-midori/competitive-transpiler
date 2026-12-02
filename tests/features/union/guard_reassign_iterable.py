def values(x):
    if isinstance(x, int):
        x = (x,)
    return list(x)

print(values(3))
print(values([4, 5]))
print(values((6, 7, 8)))

def shifted(x):
    if not isinstance(x, int):
        print('sequence')
    else:
        print('number', x)
        x = (x + 1,)
    return list(x)

print(shifted(4))
print(shifted([8, 9]))
