data = "3 1 4 1 5 9".split()
it = iter(data)
print(next(it), next(it))
n = int(next(it))
print(n, list(it))
it2 = iter([10, 20])
print(next(it2, -1), next(it2, -1), next(it2, -1), next(it2, -1))
it3 = iter("abc")
for ch in it3:
    print(ch, end=" ")
    break
print(next(it3), list(it3))
nums = iter(range(5))
total = 0
for x in nums:
    if x == 2:
        break
    total += x
print(total, next(nums), sum(nums))
d = iter({"a": 1, "b": 2})
print(next(d), next(d))
e = iter(iter([7, 8]))
print(list(e), list(e))
