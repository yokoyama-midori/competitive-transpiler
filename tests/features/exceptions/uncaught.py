def inner():
    raise ValueError("boom")


try:
    inner()
except KeyError:
    print("no")
finally:
    print("finally runs")
print("not reached")
