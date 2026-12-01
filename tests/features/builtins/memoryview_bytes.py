import os

v = memoryview(b'abcdef')
print(len(v), bool(v), v.readonly, v.nbytes, v.itemsize, v.ndim, v.format)
print(v[0], v[-1], bytes(v), v.tobytes(), v.tolist(), v.hex())
print(bytes(v[1:5]), bytes(v[::-1]), bytes(v[::2]), bytes(v[-2::-2]), bytes(v[10:]))
print(list(v[1:5:2]), bool(v[:0]))
w = v[2:]
v.release()
try:
    print(len(v))
except ValueError as e:
    print(type(e).__name__, str(e))
print(bytes(w))
w.release()
w.release()
try:
    w.tobytes()
except ValueError as e:
    print(type(e).__name__, str(e))
r, fd = os.pipe()
view = memoryview(b'hello world')
print(os.write(fd, view[6:]))
print(os.read(r, 5))
try:
    os.write(fd, view[::2])
except BufferError as e:
    print(type(e).__name__, str(e))
os.close(r)
os.close(fd)
empty = memoryview(b'abc')[0:0:2]
r, fd = os.pipe()
try:
    os.write(fd, empty)
except BufferError as e:
    print(type(e).__name__, str(e))
os.close(r)
os.close(fd)
log = []
def mark(name, value):
    log.append(name)
    return value
print(bytes(memoryview(b'abcdef')[mark('a', 1):mark('b', 5):mark('c', 2)]), log)
original = memoryview(b'abc')
alias = original
child = memoryview(original)
alias.release()
try:
    print(original[0])
except ValueError as e:
    print(type(e).__name__, str(e))
print(bytes(child), bytes(child[slice(None, None, -1)]))
x = memoryview(b'012345')
y = x.toreadonly()
x.release()
print(bytes(y), y.readonly)
try:
    print(y[100])
except IndexError as e:
    print(type(e).__name__, str(e))
try:
    print(bytes(y[::0]))
except ValueError as e:
    print(type(e).__name__, str(e))
try:
    y[0] = 42
except TypeError as e:
    print(type(e).__name__, str(e))
try:
    y[1:4] = b'abc'
except TypeError as e:
    print(type(e).__name__, str(e))
y.release()
try:
    y[0] = 42
except ValueError as e:
    print(type(e).__name__, str(e))
read_only = memoryview(b'abc')
try:
    read_only[0] += 1
except TypeError as e:
    print(type(e).__name__, str(e))
