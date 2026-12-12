# bytes() builds a byte string from: no argument, a length, a bytes or
# bytearray object, an iterable of integers in 0..255 (a list, a range, or
# a generator), or a str together with an encoding. An integer element
# outside 0..255 raises ValueError.
def odds():
    for i in range(3):
        yield i * 2 + 1


print("empty", bytes())
print("sized", bytes(4))
print("copy", bytes(b"pq"))
print("list", bytes([200, 7, 255]))
print("range", bytes(range(3, 8, 2)))
print("gen", bytes(odds()))
print("from-bytearray", bytes(bytearray(b"mn")))
print("utf8", bytes("café", "utf-8"))
print("ascii", bytes("xyz", "ascii"))
print("length", len(bytes(9)))
print("list-eq", bytes([5, 6]) == b"\x05\x06")
print("concat", bytes(2) + bytes([3]))
print("sized-bytearray", bytes(bytearray(3)))
for bad in ([256], [-1]):
    try:
        print("bad", bytes(bad))
    except ValueError:
        print("ValueError")
