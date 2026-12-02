import io
import os
import sys

path = '/tmp/competitive_transpiler_mixed_redirect_streams.txt'
for file_output in (False, True):
    buffer = io.StringIO()
    if file_output:
        stream = open(path, 'w')
    else:
        stream = buffer
    sys.stdout = stream
    print('redirected')
    sys.stdout = sys.__stdout__
    if not file_output:
        print(buffer.getvalue().strip())
    stream.close()
    if file_output:
        with open(path) as f:
            print(f.read().strip())
os.remove(path)
