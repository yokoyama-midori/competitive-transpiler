def value(flag):
    if flag:
        return [1, 2]
    return 7

for flag in [True, False]:
    x = value(flag)
    print(x in [[1.0, 2.0]])
    print(x not in [[1.0, 2.0]])
    try:
        print(x in {7, 8})
    except TypeError as e:
        print(type(e).__name__, str(e))
    try:
        print(x in {7: 'a'})
    except TypeError as e:
        print(type(e).__name__, str(e))
