import sys


def main():
    if True:
        def f(x):
            return x + 1
    else:
        def f(x):
            return x + 2
    print(f(1))
    if False:
        def g(x):
            return x + 1
    else:
        def g(x):
            return x + 2
    print(g(1))


main()

if sys.version_info[0] < 3:
    def h():
        return "py2"
else:
    def h():
        return "py3"
print(h())

n = 5
if n > 3:
    def sq(x):
        return x * x
else:
    def sq(x):
        return x + x
print(sq(4))

try:
    raise ValueError
except ValueError:
    def k():
        return "except"
else:
    def k():
        return "else"
print(k())

if len(sys.argv) > 100:
    def inp():
        return "file"
else:
    inp = lambda: "stdin"
print(inp())
