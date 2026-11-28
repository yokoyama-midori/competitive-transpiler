class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __str__(self):
        return f"({self.x}, {self.y})"

    def __repr__(self):
        return f"Point({self.x}, {self.y})"


class Plain:
    def __init__(self):
        self.v = 1

    def __str__(self):
        return "plain"


p = Point(1, 2)
print(p, str(p), repr(p), f"{p}", f"{p!r}", [p, Point(3, 4)])
print(Plain(), "ok")
q = {1: Point(0, 0)}
print(q, "pt=" + str(p), len(str(p)))
