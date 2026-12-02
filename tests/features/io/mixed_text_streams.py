import io
import os
import sys

path = '/tmp/competitive_transpiler_mixed_text_streams.txt'
with open(path, 'w') as f:
    f.write('file one\nfile two\n')

for use_file in (False, True):
    source = io.StringIO('input one\ninput two\n')
    sys.stdin = source
    if use_file:
        f = open(path, 'r')
    else:
        f = sys.stdin
    alias = f
    print(f is alias, f == alias, f is sys.stdin, f == sys.stdin)
    print(bool(f))
    print(f.readline().strip(), f.readline().strip())
    alias.close()
    print(f.closed)
    try:
        f.readline()
    except ValueError:
        print('closed')
    print(source.closed)
sys.stdin = sys.__stdin__

for from_file in (False, True):
    if from_file:
        stream = open(path, 'r')
    else:
        stream = io.StringIO('buffer\n')
    print(stream.readline().strip())
    stream.close()
    print(stream.closed)

os.remove(path)
