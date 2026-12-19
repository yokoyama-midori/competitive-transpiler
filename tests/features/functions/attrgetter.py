# operator.attrgetter with constant attribute names, multiple attributes, dotted paths, and import aliases.
import operator
import operator as op
from collections import namedtuple
from dataclasses import dataclass
from operator import attrgetter
from operator import attrgetter as getter


class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y


@dataclass
class Segment:
    a: Point
    b: Point
    weight: int


Named = namedtuple("Named", ["name", "score"])

points = [Point(3, 4), Point(1, 2), Point(2, 5)]
print(sorted(points, key=attrgetter("x"))[0].x)
get_xy = getter("x", "y")
print([get_xy(p) for p in points])
get_x_mod = op.attrgetter("x")
print([get_x_mod(p) for p in points])
get_y = operator.attrgetter("y")
print([get_y(p) for p in points])
get_x = attrgetter("x")
print([get_x(p) for p in points])
print(list(map(attrgetter("x"), points)))

segments = [
    Segment(Point(2, 0), Point(5, 0), 3),
    Segment(Point(1, 0), Point(7, 0), 9),
]
get_a_x = attrgetter("a.x")
print([get_a_x(s) for s in segments])
get_pair = attrgetter("a.x", "b.y")
print([get_pair(s) for s in segments])
print(sorted(segments, key=attrgetter("b.x"))[0].weight)
print(sorted(segments, key=attrgetter("a.x", "weight"))[0].weight)

names = [Named("b", 2), Named("a", 1)]
get_named = getter("name", "score")
print([get_named(n) for n in names])
print(sorted(names, key=attrgetter("name"))[0].score)
print(sorted(names, key=attrgetter("score"))[0].name)
