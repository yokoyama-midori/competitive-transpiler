# Expected failure: unused class body effects need code generation.
state = []


def record():
    state.append(1)
    return 1


FLAG = True
if FLAG:
    class Unused:
        value = record()

        def __init__(self, arg):
            self.arg = arg

print(state)
