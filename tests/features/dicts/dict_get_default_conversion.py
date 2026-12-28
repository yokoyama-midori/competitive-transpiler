# dict.get converts the default to the result type: a tuple of None becomes a
# tuple of Optional values, numeric defaults widen to float, and scalars of
# different kinds become a union.
d = {}
d[(1, 2)] = (["a", "b"], 5)

seq, total = d.get((1, 2), (None, None))
print(seq, total)
seq, total = d.get((3, 4), (None, None))
print(seq, total)

nums = {1: 2, 2: 4}
print(nums.get(1, 0.5) == 2, nums.get(9, 0.5))

mixed = {1: 10}
print(mixed.get(1, "missing"), mixed.get(9, "missing"))

for flag in [True, False]:
    maybe = None
    if flag:
        maybe = 7
    print(nums.get(1, maybe), nums.get(9, maybe))
