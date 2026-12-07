def build():
    xs = [3, 1, 2]
    ys = sorted(xs)
    s = "".join(map(str, ys))
    return ys, s


ys, s = build()
print(ys, s)

def nested():
    xs = [1, 2]
    def use():
        return xs
    return use()

print(nested())

x = [1, 2]
def read_global():
    return x
print(read_global())
