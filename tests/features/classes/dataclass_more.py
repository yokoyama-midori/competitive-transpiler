import dataclasses
from dataclasses import dataclass, field
from typing import ClassVar, List


@dataclass(order=True)
class Version:
    major: int
    minor: int = 0
    patch: int = 0


@dataclass
class Bag:
    name: str
    items: List[int] = field(default_factory=list)
    count: ClassVar[int] = 0

    def add(self, x):
        self.items.append(x)
        return self

    def __post_init__(self):
        Bag.count += 1
        self.size = len(self.items)


@dataclass
class Base:
    id: int
    label: str = "base"


@dataclass
class Derived(Base):
    extra: float = 0.5

    def describe(self):
        return f"{self.id}:{self.label}:{self.extra}"


@dataclasses.dataclass(eq=False)
class Plain:
    v: int


vs = [Version(1, 2, 3), Version(1, 0), Version(0, 9, 9), Version(1, 2)]
print(sorted(vs), max(vs), Version(1) < Version(1, 1), Version(2) >= Version(1, 5))
print(Version(3, 4), repr(Version(1)), Version(1, 2) == Version(1, 2, 0), Version(1) != Version(2))
b1, b2 = Bag("a"), Bag("b", [1, 2])
b1.add(5).add(6)
print(b1, b2, b1.size, b2.size, Bag.count, b1 == Bag("a", [5, 6]))
d = Derived(7, "x", 1.5)
print(d, d.describe(), Derived(1), Derived(2, extra=2.5), d == Derived(7, "x", 1.5))
print(Plain(1) == Plain(1), Plain(2).v, Plain(3))
