# Generic[T] を使うクラス（要素の型ごとに別のクラスとして使う）
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def __init__(self):
        self.items = []

    def push(self, x):
        self.items.append(x)

    def pop(self):
        return self.items.pop()

    def __len__(self):
        return len(self.items)


si = Stack()
si.push(1)
si.push(2)
ss = Stack()
ss.push("a")
print(si.pop(), len(si), ss.pop(), len(ss))
