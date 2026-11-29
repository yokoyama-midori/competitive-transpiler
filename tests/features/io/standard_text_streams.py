import io
import os
import sys

capture = io.StringIO()
sys.stdin, sys.stdout = io.StringIO("10 20\nremaining\n"), capture
print(sum(map(int, input().split())))
print(sys.stdin.readline().strip())
sys.stdout.write("direct\n")
sys.stdout.flush()
print("explicit", file=capture)
print("default", file=None)
contents = sys.stdout.getvalue()
sys.stdin, sys.stdout = sys.__stdin__, sys.__stdout__
print(repr(contents))

path = "/tmp/competitive_transpiler_standard_text_streams.txt"
with open(path, "w") as output:
    sys.stdout = output
    print("file output")
    sys.stdout = sys.__stdout__
with open(path, "r") as source:
    sys.stdin = source
    print(input())
    sys.stdin = sys.__stdin__
os.remove(path)

with open(os.devnull, "r") as source:
    sys.stdin = source
    print(repr(sys.stdin.read()))
    sys.stdin = sys.__stdin__
with open(os.devnull, "w") as output:
    sys.stdout = output
    print("discarded")
    sys.stdout = sys.__stdout__

sys.stdin, sys.stdout = None, None
print("discarded")
try:
    input()
except RuntimeError:
    sys.stderr.write("input unavailable\n")
else:
    raise AssertionError("input() should fail when stdin is None")
try:
    sys.stdout.write("discarded")
except AttributeError:
    sys.stderr.write("stdout unavailable\n")
else:
    raise AssertionError("write lookup should fail when stdout is None")
sys.stdin, sys.stdout = sys.__stdin__, sys.__stdout__
print(input())
