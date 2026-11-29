def pull(take):
    return take()

class Reader:
    def __init__(self):
        self.take = iter([10, 20]).__next__

    def read(self):
        return self.take()

iterator = iter([1, 2, 3])
take = iterator.__next__
print(iterator.__next__(), pull(take), next(iterator))
try:
    take()
except StopIteration:
    print("exhausted")
reader = Reader()
print(reader.read(), reader.read())
