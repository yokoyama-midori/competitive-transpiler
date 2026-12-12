# A slice object stores start/stop/step, with None for omitted parts.
# indices(length) normalizes them for a sequence of that length, clamping
# out-of-range bounds; a zero step raises ValueError. Slices compare by
# their three components and can index any sequence.
words = ["red", "green", "blue", "yellow"]
nums = [3, 6, 9, 12, 21, 30]
s = slice(4, 1, -1)
print(repr(s), s)
print(s.start, s.stop, s.step)
one = slice(3)
print(one.start, one.stop, one.step)
d = slice(None, 3)
print(d.start, d.stop, d.step, slice(2, 9, 2))
print(slice(2, 9, 2).indices(6), slice(None, None, -2).indices(5), slice(-4, -1).indices(8), slice(100, None).indices(4), slice(None, -100, -1).indices(3))
print(slice(2, 5) == slice(2, 5, 1), slice(2, 5) != slice(2, 6), slice(None, 4) == slice(None, 4, None))
print(words[slice(None, None, -1)], words[slice(3, 0, -1)], nums[slice(1, 4)], nums[slice(None, None, 2)])
print(words[slice(2)], nums[slice(4)], "abcdef"[slice(3)])
print("abcdef"[slice(4, 1, -1)], b"wxyz"[slice(3, None, -1)])
span = slice(1, 3)
print([w[span] for w in ["one", "two", "six"]], nums[span])
try:
    slice(0, 0, 0).indices(2)
except ValueError:
    print("ValueError")
