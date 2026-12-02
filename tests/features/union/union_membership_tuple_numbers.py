def value(flag):
    if flag:
        return (1, 2)
    return 7

for flag in [True, False]:
    x = value(flag)
    print(x in [(1.0, 2.0)])
    print(x not in [(1.0, 2.0)])
    print(x in {(1.0, 2.0)})
