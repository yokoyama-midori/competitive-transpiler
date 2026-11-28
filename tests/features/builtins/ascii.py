# ascii(): repr の、ASCII でない文字を、エスケープする（CPython の test_unicode 由来）
print(ascii('abc'), ascii('ab\\c'), ascii('\n\t'), ascii("it's"), ascii('é'), ascii('日本'), ascii('😀x'), ascii(12), ascii(1.5), ascii([1, 'é', None]), ascii(b'ab'), ascii({'k': 'ü'}), ascii(('a', 1)))
