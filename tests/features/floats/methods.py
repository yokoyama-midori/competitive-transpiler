# float methods: is_integer() / hex() / as_integer_ratio() (Python 3.12)
inf = float("inf")
nan = float("nan")
for v in [0.0, -0.0, 1.0, 1.5, -2.5, 1e100, 2.0**53, inf, -inf, nan]:
    print(v.is_integer())
print((1.5).hex(), (-0.5).hex(), (0.0).hex(), (-0.0).hex(), inf.hex(), nan.hex())
print((1e16).hex(), (5e-324).hex(), (1.0).hex())
print((0.5).as_integer_ratio(), (1.5).as_integer_ratio(), (-2.0).as_integer_ratio())
print((0.1).as_integer_ratio(), (0.0).as_integer_ratio(), (1e10).as_integer_ratio())
x = 3.25
print(x.is_integer(), x.hex(), x.as_integer_ratio())
print((2.0**62).as_integer_ratio(), (2.0**62).is_integer())
