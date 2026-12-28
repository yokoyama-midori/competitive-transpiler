# discard and remove accept an Optional argument; None is not in a set of
# non-Optional elements, so discard does nothing and remove raises KeyError.
def pick(flag):
    if flag:
        return 2
    return None


s = {1, 2, 3}
s.discard(pick(True))
s.discard(pick(False))
print(sorted(s))

for flag in [True, False]:
    x = pick(flag)
    try:
        s.remove(x)
    except KeyError as e:
        print("KeyError", e.args[0])

s.add(2)
s.remove(pick(True))
print(sorted(s))
