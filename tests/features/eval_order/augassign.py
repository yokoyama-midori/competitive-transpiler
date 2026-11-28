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


a = [1, 2, 3]
a[fi("i", 1)] += fi("v", 10)
print(a, log)
log.clear()
d = {"x": 1}
d[fs("k", "x")] += fi("v", 5)
print(d, log)
