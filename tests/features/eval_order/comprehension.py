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


print([fi("e", x) for x in [fi("i", 1), fi("j", 2)] if fb("c", x > 0)], log)
log.clear()
print({fi("k", x): fi("v", x * 2) for x in range(2)}, log)
