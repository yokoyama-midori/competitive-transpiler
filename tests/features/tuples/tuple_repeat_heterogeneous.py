def repeated(n):
    return (1, 'x') * n

for n in [-1, 0, 1, 2, 3]:
    result = repeated(n)
    print(result, len(result))
    for item in result:
        print(item)
