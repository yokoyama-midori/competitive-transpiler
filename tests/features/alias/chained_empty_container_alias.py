# A shared empty container and all of its assignment targets have one type.
d = e = {}
d[1] = []
d[1].append("x")
print(d, e)

class Box:
    def __init__(self):
        self.items = local = {}

    def put(self, key, value):
        self.items[key] = value

box = Box()
box.put(0, "y")
print(box.items)
