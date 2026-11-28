import sys

read = sys.stdin.buffer.read
readline = sys.stdin.buffer.readline
readlines = sys.stdin.buffer.readlines
first = readline()
lines = readlines()
print(first.strip(), len(lines))
for ln in lines:
    print(ln.split()[0].decode(), int(ln.split()[1]) * 2)
