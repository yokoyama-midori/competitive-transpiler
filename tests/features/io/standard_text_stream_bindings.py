import io
import sys

original_in, original_out = sys.stdin, sys.stdout
source = io.StringIO("one\ntwo\n")
capture = io.StringIO()
sys.stdin, sys.stdout = source, capture
def get_methods():
    read = sys.stdin.readline
    write = sys.stdout.write
    return read, write

read, write = get_methods()

sys.stdin, sys.stdout = None, None
write(read())
write(read())
sys.stdin, sys.stdout = original_in, original_out
print(repr(capture.getvalue()))
print(input())
