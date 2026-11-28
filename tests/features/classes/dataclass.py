from dataclasses import dataclass


@dataclass
class Item:
    name: str
    price: int
    qty: int = 1

    def total(self):
        return self.price * self.qty


@dataclass(frozen=True)
class Pos:
    x: int
    y: int


a = Item("pen", 120)
b = Item("book", 800, 2)
print(a, b, a.total(), b.total(), a == Item("pen", 120, 1), a == b)
print(Pos(1, 2), Pos(1, 2) == Pos(1, 2), {Pos(0, 0): "o"}[Pos(0, 0)])
a.qty = 5
print(a.total(), sorted([b, a], key=lambda i: i.total())[0].name)
