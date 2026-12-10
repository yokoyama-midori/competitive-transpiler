import sys
from sys import stdin

print(next(stdin).rstrip())
print(next(sys.stdin)[:-1])
print(next(stdin, "done"))
print(next(stdin, "done"))
