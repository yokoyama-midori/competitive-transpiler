from pprint import pformat

words = "the quick brown fox jumps over the lazy dog " * 6
print(pformat(words))
print(pformat([words]))
print(pformat({"k": words}))
print(pformat(words, width=30))
print(pformat(["short", words.strip(), "tail"], width=50))
print(pformat("line one\nline two is longer than the others by a fair amount of words\nline three", width=40))
print(pformat(["a\nb\nc " * 10], width=30))
print(pformat("x" * 100))
print(pformat(["x" * 100, "y"]))
print(pformat(""))
print(pformat(["it's", 'say "hi"', "tab\there", "back\\slash"]))
print(pformat(b"bytes"))
print(pformat(b"x" * 50, width=30))
print(pformat([b"abcdefgh" * 6]))
print(pformat({b"key": b"v" * 40}, width=30))
