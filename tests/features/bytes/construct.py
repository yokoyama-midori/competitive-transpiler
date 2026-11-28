# bytes() の呼び出し: 引数なし、個数、bytes、整数の並び、ジェネレータ、bytearray、str とエンコーディング（MicroPython の bytes_construct_*、bytes_gen 由来）
def gen():
    for i in range(4):
        yield i
print(bytes(), bytes(3), bytes(b"ab"), bytes([65, 66, 67]), bytes("héllo", "utf-8"), bytes("abc", "ascii"), bytes(range(5)), bytes(gen()))
print(bytes(bytearray(b"xy")), len(bytes(10)), bytes([1, 2]) == b"\x01\x02", bytes(bytearray(4)), bytes(2) + bytes([1]))
for bad in ([256], [-1]):
    try:
        print(bytes(bad))
    except ValueError:
        print("ValueError")
