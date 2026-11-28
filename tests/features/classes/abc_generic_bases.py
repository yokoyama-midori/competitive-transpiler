from abc import ABC, abstractmethod
from typing import Generic, TypeVar

T = TypeVar("T")


class Base(ABC, Generic[T]):
    def __init__(self):
        self.log = []

    @abstractmethod
    def step(self, x):
        pass

    def run(self, xs):
        out = 0
        for x in xs:
            out += self.step(x)
        return out


class Doubler(Base):
    def step(self, x):
        return x * 2


class Adder(Base[int]):
    def __init__(self, k):
        super().__init__()
        self.k = k

    def step(self, x):
        return x + self.k


class Plain(object):
    def hello(self):
        return "hi"


print(Doubler().run([1, 2, 3]), Adder(10).run([1, 2, 3]), Plain().hello())
for obj in [Doubler(), Adder(1)]:
    print(obj.run([5]))
