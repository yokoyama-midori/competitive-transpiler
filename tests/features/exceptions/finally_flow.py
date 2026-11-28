def f(n):
    try:
        if n == 1:
            return "ret"
        if n == 2:
            raise ValueError("v")
        return "end"
    except ValueError:
        return "handled"
    finally:
        print("cleanup", n)


print(f(0), f(1), f(2))
for i in range(4):
    try:
        if i == 1:
            continue
        if i == 3:
            break
        print("body", i)
    finally:
        print("fin", i)
try:
    try:
        raise RuntimeError("x")
    finally:
        print("inner finally")
except RuntimeError as e:
    print("outer", e)
