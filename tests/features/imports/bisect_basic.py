import bisect
from bisect import bisect_left, bisect_right, insort

a = [1, 3, 3, 5, 8]
print(bisect.bisect_left(a, 3), bisect.bisect_right(a, 3), bisect.bisect(a, 3))
print(bisect_left(a, 0), bisect_right(a, 100), bisect_left(a, 4), bisect_right(a, 8))
print(bisect_left(a, 3, 2), bisect_right(a, 3, 0, 2), bisect_left(a, 5, 1, 3))
insort(a, 4)
bisect.insort_left(a, 3)
bisect.insort_right(a, 3)
print(a)
b = []
for x in [5, 1, 4, 1]:
    bisect.insort(b, x)
print(b)
s = ["b", "d"]
insort(s, "c")
print(s, bisect_left(s, "c"))
t = [(1, 2), (3, 4)]
print(bisect_right(t, (1, 5)), bisect_left(t, (3, 0)))
f = [0.5, 1.5]
print(bisect_left(f, 1.0), bisect_left(f, 1))
