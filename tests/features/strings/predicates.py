for t in ["abc", "ABC", "Abc", "123", "a1", " ", "", "a b", "A1", "a_b"]:
    print(repr(t), t.isalpha(), t.isalnum(), t.isupper(), t.islower(), t.isspace(), t.isdigit(), t.isdecimal(), t.isnumeric(), t.isascii())
