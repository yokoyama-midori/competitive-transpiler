# Equal contents do not make str and bytes, or list and tuple, equal.
word = "seven"
print(b"seven" != word, word == b"seven", b"" == "", "7" == 7)
print((2, 4) == [2, 4], [2, 4] != (2, 4), () == [])
print("x" == [9], [9] != "x", (9,) == "9", 3.5 == "3.5", 7 == "7", "7" != 7)
print([2, 4] == [2, 4], (2, 4) == (2, 4), {2, 4} == {4, 2}, b"seven" == b"seven")
