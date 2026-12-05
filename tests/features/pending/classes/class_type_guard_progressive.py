class Number:
    def __init__(self, v):
        self.v = v

    def times(self, k):
        return Number(self.v * k)

    def __mul__(self, other):
        if other.__class__ == Number:
            return Number(self.v * other.v)
        else:
            return self.times(other)

    def twice(self):
        return self * 2

x = Number(3)
y = x * x
print(y.twice().v)
