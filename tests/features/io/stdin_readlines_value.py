from sys import stdin
from typing import Callable

read_all: Callable[..., list[str]] = stdin.readlines

def invoke(reader):
    return reader()

print(invoke(read_all))
print(invoke(stdin.readlines))
