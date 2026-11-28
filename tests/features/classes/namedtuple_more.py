from collections import namedtuple
from typing import NamedTuple

Edge = namedtuple("Edge", ["to", "cost"])
Pt = namedtuple("Pt", "x y")


class Item(NamedTuple):
    name: str
    price: int
    qty: int = 1

    def total(self):
        return self.price * self.qty


edges = [Edge(2, 5), Edge(1, 3), Edge(3, 1)]
print(edges, sorted(edges), min(edges, key=lambda e: e.cost), edges[0].to, edges[1][1], edges[-1][-1])
for to, cost in edges:
    print(to, cost)
a, b = Pt(1, 2)
x, y = Pt(3, 4)
print(a, b, x, y, Pt(1, 2) == Pt(1, 2), Pt(1, 2) < Pt(1, 3), len(Pt(0, 0)), hash(Pt(1, 2)) == hash(Pt(1, 2)))
seen = {Pt(0, 0), Pt(1, 1), Pt(0, 0)}
dist = {Pt(0, 0): 5}
print(len(seen), dist[Pt(0, 0)], Pt(5, 6) in seen)
it = Item("pen", 120)
print(it, it.total(), Item("book", 800, 2).total(), it.name, it[1])
print([i.total() for i in [Item("a", 1), Item("b", 2, 3)]], list(Pt(7, 8)), sum(Pt(7, 8)), max(Pt(7, 8)))
