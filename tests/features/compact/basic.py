# 変換のオプション: --compact

def gen():
    x = yield "template typename RequireOpenTextStream std::"
    yield x + " return const namespace"

g = gen()
print(next(g))
print(g.send("sent"))

data = {"template": [3, 1, 2], "typename": "x/y // not a comment"}
print(sorted(data["template"]), data["typename"])

a = 10
b = 3
print(a // b, a % b, a - -b, a / b)
print('/', len("a/b"), "std::string template")


class Box:
    def __init__(self, v):
        self.value = v

    def total(self, xs):
        s = self.value
        for x in xs:
            s += x
        return s


print(Box(5).total([1, 2, 3]))

for v in gen():
    print(v)
    break
