def words():
    print("first")
    yield "a"
    print("second")
    yield ""
    print("third")
    yield "c"
    print("end")


items = words()
print("result", "::".join(items))
print("after", next(items, "done"))
print("empty", "-".join(map(str, [])))
print("numbers", ",".join(map(str, [123, -4, 0])))


def fail():
    yield "before"
    print("error")
    raise ValueError("bad")


try:
    print("-".join(fail()))
except ValueError:
    print("caught")
