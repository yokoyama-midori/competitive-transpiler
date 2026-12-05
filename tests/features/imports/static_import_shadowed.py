def __import__(name):
    return len(name)


print(__import__("sys"), __import__("math"))
