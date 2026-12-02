import io
import os

path = '/tmp/competitive_transpiler_mixed_stream_iteration.txt'
with open(path, 'w') as f:
    f.write('one\ntwo\n')
for file_input in (False, True):
    if file_input:
        f = open(path)
    else:
        f = io.StringIO('three\nfour\n')
    print([line.strip() for line in f])
    f.close()
print(list(io.BytesIO(b'a\nb')))
os.remove(path)
