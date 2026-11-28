# int(文字列, 0) で、符号つきの接頭辞と、_ の区切り（CPython の test_int 由来）
print(int('-0x1_f', 0), int('+0b1_01', 0), int('-0o7_7', 0), int('0x_ff', 0), int('0XFF', 0), int('-1_000', 0))
print(int('-0x1_f', 16), int('0b1_1', 2), int('+0o_7', 8))
for s in ["0x_", "1__0", "_1", "1_", "0x1__f"]:
    try:
        print(int(s, 0))
    except ValueError:
        print("ValueError", s)
