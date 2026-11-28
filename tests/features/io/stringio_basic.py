import io
from io import StringIO

s = StringIO("ab\ncd\nef")
print(s.read(2), s.tell(), s.readline(), s.readline(1), s.readlines(), s.read(), s.read(5))
print(s.seek(0), s.read(None), s.read(-1), s.tell())
print(s.seek(0, 2), s.seek(0, 1), s.seek(1))
try:
    s.seek(1, 1)
except OSError as e:
    print("OSError", e, e.args)
try:
    s.seek(1, 2)
except OSError as e:
    print("OSError", e, e.args)
try:
    s.seek(-1)
except ValueError as e:
    print("ValueError", e)
try:
    s.seek(1, 3)
except ValueError as e:
    print("ValueError", e)
s.seek(0)
print(s.readlines(4), s.readlines(0))
t = io.StringIO()
print(t.write("hello"), t.write(""), t.getvalue(), t.tell())
t.seek(7)
print(t.write("Z"), t.getvalue() == "hello\0\0Z", len(t.getvalue()), t.tell())
t.seek(1)
print(t.write("EY!"), t.getvalue()[:6], t.tell())
print(t.truncate(2), t.getvalue(), t.truncate(10), t.getvalue(), t.truncate(), t.tell())
try:
    t.truncate(-1)
except ValueError as e:
    print(e)
t.writelines(["x", "y"])
print(t.getvalue())
u = io.StringIO("a\r\nb\rc\n")
print(u.readlines())
print(io.StringIO("").read(), io.StringIO("q").readline(), u.closed, u.readable(), u.isatty())
