class Node:
    def __init__(self, v):
        self.v = v
        self.next = None


def length(node):
    n = 0
    while node is not None:
        n += 1
        node = node.next
    return n


def last(node):
    while node.next is not None:
        node = node.next
    return node


a = Node(1)
b = Node(2)
a.next = b
b.next = Node(3)
print(length(a), length(None), last(a).v, a.next is b, a.next.next is None, b is not None)
x = None
print(x is None, a is None)
x = a
print(x is not None, x.v, x is a, bool(x), bool(None))
y = a if length(a) > 5 else None
print(y is None, [n.v for n in [a, b]])
