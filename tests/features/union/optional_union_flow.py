def source(flag):
    return [1, 2] if flag else None

def choose(flag, other):
    if other:
        result = 42
    else:
        result = source(flag)
    return result

for flag in (False, True):
    for other in (False, True):
        print(choose(flag, other))

def source_mixed(n):
    if n == 0:
        return None
    if n == 1:
        return 7
    return 'hello'

def choose_mixed(n):
    if n == 3:
        x = [4, 5]
    else:
        x = source_mixed(n)
    return x

for n in range(4):
    print(choose_mixed(n))
