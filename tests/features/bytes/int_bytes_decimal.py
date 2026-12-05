values = [b"0", b"123456789", b"-123456789", b"9223372036854775807", b"-9223372036854775808", b"+42", b"  -12\n", b"1_234", b"0000123", b"", b"12x", b"3__4", bytes([255])]
for value in values:
    try:
        print(repr(value), int(value))
    except ValueError as error:
        print(repr(value), type(error).__name__, str(error))
