# Custom IOBase text streams assigned to sys.stdin and sys.stdout.
import io
import sys


class FastIn(io.IOBase):
    def __init__(self, text):
        self.data = io.StringIO(text)

    def read(self, size=-1):
        return self.data.read(size)

    def readline(self, size=-1):
        return self.data.readline(size)


class FastOut(io.IOBase):
    def __init__(self):
        self.parts = []

    def write(self, s):
        self.parts.append(s)
        return len(s)

    def flush(self):
        sys.__stdout__.write("".join(self.parts))
        self.parts.clear()


sys.stdin = FastIn("3\n10 20 30\n")
sys.stdout = FastOut()
n = int(input())
a = list(map(int, input().split()))
print(n, sum(a))
sys.stdout.flush()
sys.stdout = sys.__stdout__
print("restored")
