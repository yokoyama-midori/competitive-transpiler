def setup(value):
    global getter
    getter = lambda: value


setup("captured")
print(getter())
