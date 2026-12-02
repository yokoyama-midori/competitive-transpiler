def source():
    print('base')
    return (10, 20, 30, 40)

def bound(name, value):
    print(name)
    return value

def selector():
    print('slice')
    return slice(1, 3)

print(source()[bound('start', 1):bound('stop', 4):bound('step', 2)])
print(source()[selector()])
