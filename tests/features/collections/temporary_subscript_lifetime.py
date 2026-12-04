def index():
    return 1

def make_list():
    return [101, 202, 303]

def make_dict():
    return {1: 404, 2: 505}

def make_nested():
    return [[1], [2]]

def key():
    return 2

print(make_list()[index()])
print(make_dict()[key()])
make_nested()[index()].append(3)
a = [[1], [2]]
a[index()].append(9)
print(a)
shared = [7]
def make_shared():
    return [[0], shared]
make_shared()[index()].append(8)
print(shared)

def make_nested_dict():
    return {2: shared}
make_nested_dict()[key()].append(9)
print(shared)
