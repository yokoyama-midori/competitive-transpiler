import sys
from typing import Callable

read: Callable[..., str] = sys.stdin.readline

def read_twice(reader):
    print(repr(reader()), repr(reader()))

read_twice(read)
read_twice(sys.stdin.readline)
