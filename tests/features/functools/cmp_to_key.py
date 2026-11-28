from functools import cmp_to_key
import functools


def by_len_then_alpha(a, b):
    if len(a) != len(b):
        return len(a) - len(b)
    if a < b:
        return -1
    return 1 if a > b else 0


def desc(a, b):
    return b - a


words = ["pear", "fig", "apple", "kiwi", "date", "banana", "fig"]
print(sorted(words, key=cmp_to_key(by_len_then_alpha)))
print(sorted(words, key=functools.cmp_to_key(by_len_then_alpha), reverse=True))
nums = [3, 1, 4, 1, 5, 9, 2, 6]
nums.sort(key=cmp_to_key(desc))
print(nums)
pairs = [(2, "b"), (1, "z"), (2, "a"), (1, "y")]
pairs.sort(key=cmp_to_key(lambda p, q: p[0] - q[0]))
print(pairs)
pairs.sort(key=cmp_to_key(lambda p, q: q[0] - p[0]), reverse=True)
print(pairs)
