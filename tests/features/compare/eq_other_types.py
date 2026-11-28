# 型の違う値の == と !=（結果は、常に False と True になる。CPython の test_unicode、test_dict、test_range 由来）
print('abc' == b'abc', b'a' != 'a', b'' == '', 'x' != b'x')
print([1] == (1,), [] == (), (1, 2) != [1, 2], [] != ())
print('a' == [1], [1] != 'a', 1 == 'a', 'a' != 1, (1,) == 'a')
print([1, 2] == [1, 2], (1,) == (1,), {1} == {1}, b'a' == b'a')
