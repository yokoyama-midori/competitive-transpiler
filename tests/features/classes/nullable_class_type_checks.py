class Number:
    def __init__(self, value):
        self.value = value


values = [Number(7), None, 4]
for value in values:
    print(isinstance(value, Number), type(value) is Number)
    if isinstance(value, Number):
        print(value.value)
    else:
        print(value)
