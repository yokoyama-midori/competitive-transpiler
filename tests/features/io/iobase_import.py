# IOBase imported directly from io.
import sys
from io import IOBase, StringIO


class FastIn(IOBase):
    def __init__(self):
        self.data = StringIO("2\n")

    def readline(self, size=-1):
        return self.data.readline(size)


sys.stdin = FastIn()
print(input())
