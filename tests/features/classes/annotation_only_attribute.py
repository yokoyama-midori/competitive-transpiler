# クラス本体の、値のない型注釈（w: int）は、実行時には何もしない（属性は、__init__ などの代入で作られる）
class Point:
    x: int
    y: int
    tags: list[str]

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.tags = []
        self.tags.append("origin" if x == 0 and y == 0 else "other")


p = Point(0, 0)
q = Point(2, 3)
print(p.x, p.y, p.tags)
print(q.x + q.y, q.tags)
