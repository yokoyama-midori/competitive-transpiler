import io

b = io.BytesIO(b"ab\ncd\nef")
print(b.read(2), b.tell(), b.readline(), b.readline(1), b.readlines(), b.read(), b.read(5))
print(b.seek(0), b.read(None), b.read(-1))
print(b.seek(-3, 2), b.read(), b.seek(1), b.seek(1, 1), b.tell(), b.read(3))
print(b.seek(-100, 1), b.seek(-100, 2), b.seek(3, 2), b.read(), b.readline())
b.seek(0)
print(b.readline(2), b.readline(0), b.readline(None), b.readline(-3), b.readline(100))
b.seek(0)
print(b.readlines(4), b.readlines(0))
b.seek(0)
print(b.readlines(-1), b.readlines(1))
b.seek(0)
print(b.readlines(1), b.readlines(100), b.getvalue())
print(io.BytesIO().read(), io.BytesIO(b"").readline(), io.BytesIO().readlines(), io.BytesIO().tell())
c = io.BytesIO(b"xyz")
c.seek(10)
print(c.read(), c.readline(), c.readlines(), c.tell())
for bad in (-1,):
    try:
        c.seek(bad)
    except ValueError as e:
        print(e)
try:
    c.seek(1, 3)
except ValueError as e:
    print(e, e.args)
