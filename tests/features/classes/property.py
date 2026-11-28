class Circle:
    def __init__(self, r):
        self._r = r

    @property
    def radius(self):
        return self._r

    @radius.setter
    def radius(self, v):
        if v < 0:
            v = 0
        self._r = v

    @property
    def diameter(self):
        return self._r * 2


c = Circle(3)
print(c.radius, c.diameter)
c.radius = 10
print(c.radius, c.diameter)
c.radius = -4
print(c.radius)
