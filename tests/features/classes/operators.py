class Vec:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __add__(self, o):
        return Vec(self.x + o.x, self.y + o.y)

    def __sub__(self, o):
        return Vec(self.x - o.x, self.y - o.y)

    def __mul__(self, k):
        return Vec(self.x * k, self.y * k)

    def __neg__(self):
        return Vec(-self.x, -self.y)

    def __eq__(self, o):
        return self.x == o.x and self.y == o.y

    def __lt__(self, o):
        return (self.x, self.y) < (o.x, o.y)

    def __hash__(self):
        return hash((self.x, self.y))

    def __repr__(self):
        return f"Vec({self.x}, {self.y})"


a, b = Vec(1, 2), Vec(3, 4)
print(a + b, b - a, a * 3, -a, a == Vec(1, 2), a != b, a < b, b < a)
pts = [Vec(2, 1), Vec(1, 5), Vec(1, 2)]
print(sorted(pts), min(pts), max(pts))
seen = {Vec(1, 1), Vec(1, 1), Vec(2, 2)}
print(len(seen), Vec(2, 2) in seen)
total = Vec(0, 0)
for p in pts:
    total = total + p
total += Vec(1, 1)
print(total)
