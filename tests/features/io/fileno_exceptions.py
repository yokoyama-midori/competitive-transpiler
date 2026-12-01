import io
from io import UnsupportedOperation as NoDescriptor

for value in range(3):
    try:
        io.BytesIO().fileno()
    except NoDescriptor as e:
        print(type(e).__name__, str(e))
try:
    raise io.UnsupportedOperation('example')
except ValueError as e:
    print(type(e).__name__, str(e))
