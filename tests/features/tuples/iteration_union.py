for flag in (True, False):
    value = 1 if flag else "a"
    optional = 3 if flag else None
    print(list((value, 2)))
    for item in (optional, 2):
        print(item)
    print(list((value, 2.5)))
    for other in (2.5, value, optional):
        print(other)
