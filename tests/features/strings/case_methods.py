for t in ["hello world", "HELLO", "mIxEd cAsE", "123abc", "", "it's a test", "a-b c_d"]:
    print(repr(t), t.capitalize(), t.title(), t.swapcase(), t.casefold(), t.upper(), t.lower())
