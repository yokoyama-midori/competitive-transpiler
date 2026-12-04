values = [b"", b" \t\r\n", b"one", b" a  b\tc\n", bytes([0, 255, 32, 97, 0]), b"a,,b,", b"a\r\nb\nc\rd\ve\ff\x1cg"]
for value in values:
    print(value.split(), value.split(None, 0), value.split(None, 1))
    print(value.rsplit(), value.rsplit(None, 0), value.rsplit(None, 1))
    print(value.split(b",", 1), value.rsplit(b",", 1))
    print(value.splitlines(), value.splitlines(True))
for separator in [b"", b"x"]:
    try:
        print(b"a b".split(separator))
    except ValueError:
        print("invalid separator")
