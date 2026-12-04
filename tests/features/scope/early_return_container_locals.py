def build(n):
    if n == 0:
        return [99]
    if n < 0:
        raise ValueError("negative")
    result = []
    for i in range(n):
        result.append(i)
    return result


def guarded_reference(n):
    first = [n]
    if n == 0:
        return first
    second = first
    second.append(7)
    return first


def with_nested(n):
    if n == 0:
        return [0]
    values = [n]
    def append():
        values.append(1)
    append()
    return values


print(build(0), build(4))
try:
    build(-1)
except ValueError:
    print("negative")
print(guarded_reference(0), guarded_reference(2))
print(with_nested(0), with_nested(2))
