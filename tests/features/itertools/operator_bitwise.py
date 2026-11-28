# operator.and_、or_、xor、lshift、rshift（直接の呼び出しと、reduce、accumulate、key= に渡す形。yukicoder no2535、no2557、no2894 など）
from functools import reduce
from itertools import accumulate
from operator import and_, lshift, or_, rshift, xor

print(and_(12, 10), or_(12, 10), xor(12, 10), lshift(1, 5), rshift(64, 3))
print(reduce(xor, [1, 2, 3, 4]), reduce(and_, [7, 5, 3]), reduce(or_, [1, 2, 4]), reduce(lshift, [1, 2, 3]))
print(list(accumulate([1, 2, 4, 8], xor)), list(accumulate([15, 7, 3], and_)), list(accumulate([1, 2, 4], or_)))
print(sorted([3, 1, 2], key=lambda v: xor(v, 1)))
print(xor(True, False), and_(True, True), or_({1}, {2}) == {1, 2}, and_({1, 2}, {2}), xor({1, 2}, {2, 3}) == {1, 3})
