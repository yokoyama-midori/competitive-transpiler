import os

r, w = os.pipe()
print(os.write(w, b"hello\nworld\n"))
print(os.write(w, b""))
print(os.fstat(r).st_size)
st = os.fstat(w)
print(st.st_size + 1)
print(os.read(r, 5))
print(os.read(r, 0))
os.close(w)
print(os.read(r, 100))
print(os.read(r, 100))
os.close(r)

for fd in (r, 99):
    try:
        os.read(fd, 1)
    except OSError as e:
        print(e, e.args)

r2, w2 = os.pipe()
os.close(r2)
try:
    os.write(w2, b"x")
except BrokenPipeError as e:
    print("broken", e.args)
try:
    os.read(0, -1)
except OSError as e:
    print(e)
try:
    os.fstat(99)
except OSError as e:
    print(e)
try:
    os.close(99)
except OSError as e:
    print(e)
