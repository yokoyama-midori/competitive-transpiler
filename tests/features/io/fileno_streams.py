import io
import sys

print(sys.stdin.fileno() == 0, sys.stdout.fileno() == 1, sys.stderr.fileno() == 2)
print(sys.__stdin__.fileno() == 0, sys.__stdout__.fileno() == 1, sys.__stderr__.fileno() == 2)
print(sys.stdin.buffer.fileno() == 0, sys.stdout.buffer.fileno() == 1)
print(sys.stderr.buffer.fileno() == 2, sys.__stdin__.buffer.fileno() == 0, sys.__stdout__.buffer.fileno() == 1, sys.__stderr__.buffer.fileno() == 2)
source = io.StringIO('abc')
sys.stdin = source
try:
    sys.stdin.fileno()
except io.UnsupportedOperation as e:
    print(type(e).__name__, str(e))
sys.stdin = sys.__stdin__
s = io.StringIO()
try:
    s.fileno()
except ValueError as e:
    print(type(e).__name__, str(e))
b = io.BytesIO()
b.close()
try:
    b.fileno()
except OSError as e:
    print(type(e).__name__, str(e))
