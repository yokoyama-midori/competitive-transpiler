import io

f = io.BytesIO(b"abc")
print(f.closed, f.read(1))
print(f.close(), f.closed, f.close())
try:
    f.read()
except ValueError as e:
    print("read", e, e.args)
try:
    f.readline()
except ValueError as e:
    print("readline", e, e.args)
try:
    f.readlines()
except ValueError as e:
    print("readlines", e, e.args)
try:
    f.tell()
except ValueError as e:
    print("tell", e, e.args)
try:
    f.getvalue()
except ValueError as e:
    print("getvalue", e, e.args)
try:
    f.flush()
except ValueError as e:
    print("flush", e, e.args)
try:
    f.readable()
except ValueError as e:
    print("readable", e, e.args)
try:
    f.truncate()
except ValueError as e:
    print("truncate", e, e.args)
try:
    f.seek(0)
except ValueError as e:
    print(e)
try:
    f.write(b'x')
except ValueError as e:
    print(e)

g = io.StringIO("abc")
print(g.closed, g.read(1))
print(g.close(), g.closed, g.close())
try:
    g.read()
except ValueError as e:
    print("read", e, e.args)
try:
    g.readline()
except ValueError as e:
    print("readline", e, e.args)
try:
    g.readlines()
except ValueError as e:
    print("readlines", e, e.args)
try:
    g.tell()
except ValueError as e:
    print("tell", e, e.args)
try:
    g.getvalue()
except ValueError as e:
    print("getvalue", e, e.args)
try:
    g.flush()
except ValueError as e:
    print("flush", e, e.args)
try:
    g.readable()
except ValueError as e:
    print("readable", e, e.args)
try:
    g.truncate()
except ValueError as e:
    print("truncate", e, e.args)
try:
    g.seek(0)
except ValueError as e:
    print(e)
try:
    g.write('x')
except ValueError as e:
    print(e)
