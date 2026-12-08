ret = [[None] * 2 for _ in range(2)]
ret[0][0] = "a"
ret[0][1] = "b"
print(ret[0][0], ret[0][1])

x: list[str | None] | str = [None, None]
print(x)
