import builtins

class FastIO:
    def __init__(self, prefix):
        self.prefix = prefix

    def input(self):
        return self.prefix

    def print(self, *values, sep=" "):
        builtins.print(*values, sep=sep)

io = FastIO("first")
input, print = io.input, io.print
io = FastIO("second")
print(input(), io.input(), sep=":")

def local():
    reader, writer = io.input, io.print
    writer(reader(), "local", sep="/")

local()
