# An instance field that only aliases the os module.
import os


class Reader:
    def __init__(self, fd):
        self.os = os
        self.fd = fd

    def read(self, size):
        return self.os.read(self.fd, size)


data = Reader(0).read(32)
print(data.decode().strip())
