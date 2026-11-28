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
a.insert(fi("i", 1), fi("v", 9))
print(a, log)
log.clear()
s = "a-b-c"
print(s.replace(fs("o", "-"), fs("n", "+")), log)
log.clear()
d = {}
print(d.setdefault(fi("k", 1), fi("v", 2)), log)
