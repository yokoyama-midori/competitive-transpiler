import os
from os import path

print(os.path.exists("/"), os.path.exists("/no/such/path/xyz"), path.exists("/"))
print(os.path.isdir("/"), os.path.isfile("/"), os.path.isfile("/no/such/file"))
if os.path.exists("input.txt"):
    print("local")
else:
    print("judge")
