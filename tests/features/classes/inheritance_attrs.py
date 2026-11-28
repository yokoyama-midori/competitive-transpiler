class Node:
    kind = "node"
    count = 0

    def __init__(self, val):
        self.val = val
        self.next = None
        Node.count += 1

    @property
    def double(self):
        return self.val * 2

    @staticmethod
    def make(v):
        return Node(v)

    @classmethod
    def label(cls):
        return "label"

    def link(self, other):
        self.next = other
        return other

    def chain(self):
        out = [self.describe()]
        cur = self.next
        while cur is not None:
            out.append(cur.describe())
            cur = cur.next
        return out

    def describe(self):
        return f"{self.kind}:{self.val}"


class Special(Node):
    kind = "special"

    def __init__(self, val, tag):
        super().__init__(val)
        self.tag = tag

    def describe(self):
        return f"{super().describe()}#{self.tag}"


class Plain(Node):
    pass


head = Node(1)
mid = head.link(Special(2, "x"))
mid.link(Plain(3))
print(head.chain())
print(head.double, mid.double, Plain(4).double, Node.label(), Special.label(), Plain.label())
print(Node.make(7).val, Special.make(8).val, Node.count)
nodes = [Plain(1), Special(2, "y"), Node(3)]
print([n.describe() for n in nodes], sum(n.val for n in nodes))
holder = Node(0)
holder.next = Special(9, "z")
print(holder.next.describe())
