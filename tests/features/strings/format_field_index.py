class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y


edges = [[3, 1, 5], [7, 2, 9]]
print("\n".join(map("{0[0]} {0[1]} {0[2]}".format, edges)))
print("{0[0]} {0[1]}".format([10, 20]))
print("{0[key]}".format({"key": 3}))
print("{name[0]}-{name[1]}".format(name=["x", "y"]))
print("{0[0][1]}".format([[4, 5]]))
print("{0[0]}".format(("a", "b")))
p = Point(2, 7)
print("{0.x},{0.y}".format(p))
print("{0[0]:03d} {0[1]!r}".format([7, "z"]))
print("{[0]} {[1]}".format("ab", "cd"))
print("{0[0]} {1}".format(*[["s", "t"], 99]))
