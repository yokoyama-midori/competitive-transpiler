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


a = [0, 0, 0]
a[fi("i", 1)] = fi("v", 7)
print(a, log)
log.clear()
d = {}
d[fs("k", "x")] = fi("v", 1)
print(d, log)
log.clear()
a[fi("i", 0)], a[fi("j", 2)] = fi("x", 5), fi("y", 6)
print(a, log)
