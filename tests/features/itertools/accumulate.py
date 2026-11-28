from itertools import accumulate

print(list(accumulate([1, 2, 3, 4])), list(accumulate([1.5, 2.5])), list(accumulate(["a", "b", "c"])))
print(list(accumulate([1, 2, 3], lambda a, b: a * b)), list(accumulate([3, 1, 2], lambda a, b: max(a, b))))
print(list(accumulate([1, 2, 3], initial=10)), list(accumulate([1, 2, 3], lambda a, b: a + b, initial=100)))
print(list(accumulate(range(5))))
a = [1, 0, 1, 1, 0]
prefix = [0] + list(accumulate(a))
print(prefix, prefix[4] - prefix[1])
print(list(accumulate(map(int, "1 2 3".split()))))
