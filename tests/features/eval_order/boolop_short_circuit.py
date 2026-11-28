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


print(fi("a", 0) and fi("b", 1), log)
log.clear()
print(fi("a", 1) or fi("b", 2), log)
log.clear()
print(fi("a", 1) and fi("b", 2) and fi("c", 3), log)
log.clear()
print(fi("a", 0) or fi("b", 0) or fi("c", 4), log)
log.clear()
print(fb("c", True) if fb("t", True) else fb("e", False), log)
