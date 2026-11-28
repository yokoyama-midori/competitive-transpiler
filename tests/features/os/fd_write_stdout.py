import os

n = os.write(1, b"hello\n")
m = os.write(1, b"x" * 3 + b"\n")
os.write(2, b"to stderr\n")
os.write(1, b"n=" + str(n).encode() + b" m=" + str(m).encode() + b"\n")
os.write(1, b"")
