# Iterating a union of a list and an empty tuple: the empty tuple branch must
# compile even though it has no element type.
def pick(flag, values):
    if flag:
        return values
    return ()


for flag in [False, True]:
    r = (0, pick(flag, ["a", "b"]))
    if r[1]:
        print("\n".join(r[1]))
    else:
        print("empty")
