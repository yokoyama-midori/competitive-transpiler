s = "hello world, hello"
print(s.index("o"), s.index("hello", 1), s.index("o", 5), s.index("o", 5, 9), s.rindex("hello"), s.rindex("o", 0, 5))
print("abc".index("c"), "abc".index(""), "abcabc".rindex("bc"), "abc".index("b", -2))
