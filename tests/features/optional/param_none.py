def greet(name, title=None):
    if title is None:
        return "Hi " + name
    return "Hi " + title + " " + name


def clamp(x, lo=None, hi=None):
    if lo is not None and x < lo:
        return lo
    if hi is not None and x > hi:
        return hi
    return x


def walk(node, depth):
    if node is None:
        return depth
    return depth + node


print(greet("Bob"), greet("Ann", "Dr"), greet("Cy", title="Mx"))
print(clamp(5), clamp(5, 6), clamp(5, hi=3), clamp(5, 1, 9), clamp(-1, lo=0, hi=2))
print(walk(None, 1), walk(4, 1))
