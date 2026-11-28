# math.prod: int の積、float の積、start、list と tuple と range（yukicoder no1936 などの import 由来）
import math
print(math.prod([1, 2, 3, 4]), math.prod((2, 5)), math.prod([1.5, 2.0]), math.prod([2, 3], start=10), math.prod([1, 2], start=1.5), math.prod([0.1] * 3))
x = [3, 4, 5]
print(math.prod(x) % 7, math.prod(v * 2 for v in x), math.prod(range(1, 6)), math.prod(x, start=2), math.prod([2, 3, 4][1:]))
