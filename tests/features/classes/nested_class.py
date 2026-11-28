# クラスの中で定義したクラス（Outer.Inner の形で参照する）
from typing import List, NamedTuple, Optional


class Graph:
    class Edge(NamedTuple):
        src: int
        dst: int

    class Node:
        __slots__ = ["value", "next"]

        def __init__(self, value):
            self.value = value
            self.next: Optional[Graph.Node] = None

    def __init__(self):
        self.nodes: List[Graph.Node] = []
        self.edges: List[Graph.Edge] = []

    def add(self, a, b):
        self.nodes.append(Graph.Node(a))
        self.edges.append(Graph.Edge(a, b))
        return len(self.edges) - 1

    def get(self, i) -> Edge:
        return self.edges[i]

    def make(self, v):
        return self.Node(v)


g = Graph()
g.add(1, 2)
g.add(3, 4)
e = g.get(1)
print(e.src, e.dst, e)
print([n.value for n in g.nodes], g.nodes[0].next)
print(type(e).__name__, type(g.nodes[0]).__name__)
print(g.make(7).value)
