for text in ["0", "-0", "123456789", "-9223372036854775808", "9223372036854775807", "+42", "  -1_234\n", "00012"]:
    print(int(text))
for text in ["", "+", "1_", "1__2", "12x", "--1"]:
    try:
        print(int(text))
    except ValueError:
        print("invalid")
