# slice オブジェクト: 作成、属性、indices、比較、表示、添字での読み出し（CPython の test_slice 由来）
s = slice(1, 2, 3)
print(repr(s), s, slice(5), slice(None), slice(1, 4), slice(None, None, -1))
print(s.start, s.stop, s.step, slice(5).start, slice(5).stop)
print(slice(None).indices(10), slice(2, 20).indices(5), slice(None, None, -1).indices(4), slice(-3, None).indices(10), slice(1, 5, 2).indices(3))
print(slice(1, 2) == slice(1, 2), slice(1, 2) != slice(1, 3), slice(1) == slice(None, 1, None))
a = [10, 20, 30, 40, 50]
t = "abcdef"
print(a[slice(1, 3)], a[slice(None, None, 2)], a[slice(None, None, -1)], t[slice(2)], t[slice(1, None)], t[slice(None, None, -2)], b"abcd"[slice(1, 3)])
sl = slice(0, 2)
print([x[sl] for x in ["abc", "xyz"]], a[sl])
try:
    slice(None, None, 0).indices(3)
except ValueError:
    print("ValueError")
