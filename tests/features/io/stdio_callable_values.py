import sys

def read_and_write(reader, writer, flush):
    count = writer(reader())
    flush()
    return count

count = read_and_write(sys.stdin.read, sys.stdout.write, sys.stdout.flush)
print(count)
