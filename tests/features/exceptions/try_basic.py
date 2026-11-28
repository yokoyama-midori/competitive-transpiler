def parse(s):
    try:
        return int(s)
    except ValueError:
        return -1


def safe_div(a, b):
    try:
        r = a // b
    except ZeroDivisionError:
        r = 0
    else:
        r += 1
    finally:
        print("done", a, b)
    return r


print(parse("12"), parse("x"), parse(" 7 "))
print(safe_div(7, 2), safe_div(1, 0))
total = 0
for tok in "3 a 4 b 5".split():
    try:
        total += int(tok)
    except:
        continue
print(total)
data = [1, 2, 3]
try:
    print(data[5])
except IndexError as e:
    print("caught", e)
try:
    d = {"a": 1}
    print(d["k"])
except KeyError as e:
    print("key", e, repr(e), e.args)
try:
    print(1 / 0)
except (ValueError, ZeroDivisionError) as e:
    print("zde", e)
