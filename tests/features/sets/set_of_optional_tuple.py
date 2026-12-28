# Building and updating a set whose elements became Optional[tuple]
def maybe(flag):
    if flag:
        return (1, 2)
    return None


ns = set()
k = (1, 2)
ns = set([k])
ns.add(maybe(True))
ns |= {k}
print(len(ns))
