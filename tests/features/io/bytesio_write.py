import io

b = io.BytesIO()
print(b.write(b"hello"), b.write(b""), b.tell(), b.getvalue())
print(b.seek(1), b.write(b"EY"), b.getvalue(), b.tell())
print(b.seek(10), b.write(b""), b.getvalue(), b.tell())
print(b.write(b"X"), b.getvalue(), b.tell())
print(b.write(b"!"), len(b.getvalue()))
b.writelines([b"a", b"bc"])
print(b.getvalue())
print(b.truncate(3), b.getvalue(), b.tell())
print(b.truncate(100), b.getvalue(), b.truncate(), b.getvalue())
print(b.truncate(0), b.getvalue(), b.tell())
try:
    b.truncate(-1)
except ValueError as e:
    print(e)
c = io.BytesIO(b"abcdef")
c.seek(2)
print(c.write(b"XYZW"), c.getvalue(), c.tell(), c.read())
d = io.BytesIO(b"keep")
print(d.write(b"__"), d.getvalue(), d.read())
alias = d
alias.write(b"!")
print(d.getvalue(), alias.tell())
print(d.readable(), d.writable(), d.seekable(), d.isatty(), d.flush())
