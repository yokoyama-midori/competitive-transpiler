import atexit

def announce():
    print("done")

class Buffer:
    def __init__(self, name):
        self.name = name
        atexit.register(self.flush)

    def flush(self):
        print(self.name)

atexit.register(announce)
buffer = Buffer("initial")
buffer.name = "updated"
buffer = Buffer("new")
atexit.register(lambda: print("last"))
print("main")
