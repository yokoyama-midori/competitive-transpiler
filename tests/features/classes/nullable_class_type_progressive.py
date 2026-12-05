class Number:
    def __init__(self, value):
        self.value = value

    def multiply(self, other):
        if other.__class__ == Number:
            return self.value * other.value
        elif other is None:
            return 0
        else:
            return self.value * other

    def triple(self):
        return self.multiply(3)


n = Number(4)
print(n.multiply(Number(5)), n.multiply(None), n.triple())
