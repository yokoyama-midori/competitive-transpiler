print(__debug__)
if __debug__:
    print("debug on")
x = 1 if __debug__ else 2
print(x)
assert __debug__
