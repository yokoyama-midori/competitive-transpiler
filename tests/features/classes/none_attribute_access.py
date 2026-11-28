class Node:
    def __init__(self, v):
        self.v = v
        self.next = None


a = Node(1)
print(a.next is None, a.v)
x = a.next
print(x is None)
print(x.v)
print("not reached")
