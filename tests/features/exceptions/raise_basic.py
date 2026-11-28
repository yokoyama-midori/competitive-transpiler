def check(n):
    if n < 0:
        raise ValueError("negative: " + str(n))
    if n == 0:
        raise ZeroDivisionError
    if n > 100:
        raise RuntimeError("too big", n)
    return n * 2


for v in (5, -1, 0, 200):
    try:
        print(check(v))
    except ValueError as e:
        print("value", e)
    except ZeroDivisionError as e:
        print("zero", repr(e), e.args)
    except Exception as e:
        print("exc", e, e.args)

try:
    try:
        raise KeyError("inner")
    except KeyError as e:
        print("handling", e)
        raise
except KeyError as e2:
    print("outer", e2)

try:
    raise TypeError("a") from None
except TypeError as e:
    print(e)
err = ValueError("kept")
try:
    raise err
except ValueError as e:
    print(str(e))
