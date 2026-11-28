def kind(f):
    try:
        f()
    except ArithmeticError as e:
        return "arith: " + str(e)
    except LookupError as e:
        return "lookup: " + str(e)
    except Exception as e:
        return "other: " + str(e)
    return "ok"


def z():
    return 1 // 0


def idx():
    return [1][2]


def key():
    d = {"a": 1}
    return d["z"]


def val():
    return int("q")


def fine():
    return 1


print(kind(z), kind(idx), kind(key), kind(val), kind(fine))
try:
    try:
        [].pop()
    except KeyError:
        print("not reached")
except Exception as e:
    print("outer", e)
try:
    pass
except BaseException:
    print("no")
