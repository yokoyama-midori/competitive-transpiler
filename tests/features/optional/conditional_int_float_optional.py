# A conditional between Optional[int] and float keeps both None and the int/float union
values = [None, 2]
for flag in (True, False):
    for i in (0, 1):
        x = values[i] if flag else 1.5
        print(x)
