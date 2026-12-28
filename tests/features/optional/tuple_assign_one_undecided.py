# An unused empty list next to a list of Optional values in tuple assignment
def maybe(flag):
    if flag:
        return "a"
    return None


r, s = [], []
s.append(maybe(True))
print(s)
