shared = 11
counter = 1
independent = 8

def read():
    return shared + counter

def update():
    global counter
    counter += 2

class Reader:
    def value(self):
        return shared

def outer():
    def inner():
        return shared
    return inner()

def generator():
    yield shared

update()
print(read(), Reader().value(), outer(), list(generator()), independent)
shared = 20
print(read(), Reader().value(), outer(), list(generator()), independent)
