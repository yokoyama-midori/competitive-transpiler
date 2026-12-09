# Module aliases and submodules held only as instance qualifiers.
import os
import os as o


class Paths:
    def __init__(self):
        self.m = o
        self.p = os.path

    def exists(self, path):
        return self.m.path.exists(path)

    def join(self, a, b):
        return self.p.join(a, b)


p = Paths()
print(p.join("a", "b"))
print(p.exists("."))
