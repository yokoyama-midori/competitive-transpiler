log = []


def fi(tag, v):
    log.append(tag)
    return v


def fs(tag, v):
    log.append(tag)
    return v


def fb(tag, v):
    log.append(tag)
    return v


a = [[10, 20], [30, 40]]
print(a[fi("i", 1)][fi("j", 0)], log)
d = {"k": {"z": 5}}
print(d[fs("k", "k")][fs("z", "z")], log)
