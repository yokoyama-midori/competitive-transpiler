import sys

lines = sys.stdin.readlines()
print(len(lines))
for ln in lines:
    print(repr(ln))
