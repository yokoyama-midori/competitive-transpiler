def result(n, flag=False):
    dist = [0] * n
    prev = [-1] * n if flag else None
    if flag:
        return dist, prev
    return dist

def unpack(n, flag):
    try:
        a, b = result(n, flag)
        print(a, b)
    except ValueError:
        print('bad length')

unpack(3, True)
unpack(2, False)
unpack(3, False)
