g = [1, 2]


def push(v):
    g.append(v)


def swap_in():
    h = g
    h[0] = 100


push(3)
swap_in()
print(g)
