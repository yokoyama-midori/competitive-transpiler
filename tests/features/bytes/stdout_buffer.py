import sys

sys.stdout.buffer.write(b"abc\n")
sys.stdout.buffer.write("x y".encode() + b"\n")
sys.stdout.flush()
print("done")
