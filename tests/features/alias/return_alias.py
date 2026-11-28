store = [0]


def get():
    return store


x = get()
x.append(1)
print(store, x)
y = get()[:]
y.append(2)
print(store, y)
