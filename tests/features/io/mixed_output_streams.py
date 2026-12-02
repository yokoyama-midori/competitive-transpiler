import io
import os

path = '/tmp/competitive_transpiler_mixed_output_streams.txt'
for use_file in (False, True):
    if use_file:
        output = open(path, 'w')
    else:
        output = io.StringIO()
    print('hello', 42, file=output)
    output.flush()
    output.close()
    print(output.closed)
    if use_file:
        with open(path) as f:
            print(f.read().strip())
os.remove(path)
