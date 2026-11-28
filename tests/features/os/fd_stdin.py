import os

n = os.fstat(0).st_size
head = os.read(0, 3)
data = head
while True:
    chunk = os.read(0, 4)
    if not chunk:
        break
    data += chunk
lines = data.split(b"\n")
total = len(data)
print(n, head, total, lines)
print(os.read(0, 10), os.read(0, 0))
