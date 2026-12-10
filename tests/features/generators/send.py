

def gen():
    x = yield 1
    print("got", x)
    y = yield 2
    print("got", y)


g = gen()
print(next(g))
print(g.send(10))
try:
    g.send(20)
except StopIteration:
    print("stop")



def counter():
    x = yield 0
    while True:
        x = yield x + 1


c = counter()
print(next(c))
print(c.send(10))
print(c.send(20))
print(c.send(30))
