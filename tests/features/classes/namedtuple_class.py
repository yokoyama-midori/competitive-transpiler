from typing import NamedTuple


class Edge(NamedTuple):
    u: int
    v: int
    w: int = 1


e = Edge(1, 2, 5)
f = Edge(3, 4)
print(e, f, e.u, e[1], e.w + f.w, sorted([e, f]), e == Edge(1, 2, 5))
u, v, w = e
print(u, v, w, len(e))
