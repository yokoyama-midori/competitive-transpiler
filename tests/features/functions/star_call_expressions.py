def combine(a, b):
    return a * 10 + b

def numbers(text):
    print("read", text)
    return list(map(int, text.split()))

print(",".join(map(str, (combine(*numbers(text)) for text in ["1 2", "3 4"]))))
print([combine(*numbers(text)) for text in ["5 6", "7 8"]])
call = lambda text: combine(*numbers(text))
print(call("9 0"))

def first():
    print("first")
    return 4

print(combine(first(), *numbers("2")))
print(False and combine(*numbers("1 2")) == 12)

for text in ["1", "1 2 3"]:
    try:
        combine(*numbers(text))
    except TypeError:
        print("wrong number of arguments")

def clear_values(values):
    values.clear()
    return 3

def with_keyword(a, b, *, c):
    return a + b + c

values = [1, 2]
try:
    with_keyword(*values, c=clear_values(values))
except TypeError:
    print("arguments cleared")
values = [2]
print(with_keyword(1, *values, c=clear_values(values)))
