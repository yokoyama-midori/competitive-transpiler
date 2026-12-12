# Check all three Unicode escape widths, quoting, and nested representations.
samples = ["plain text", "back\\slash", 'say "hi"', "don't", "tab\there\n", "café", "東京", "x🚀y", "", "\x07\x1b"]
for s in samples:
    print(ascii(s))
print(ascii(-42), ascii(2.5), ascii([0, 'ß', None]), ascii(b'\x01\x7f~'), ascii({'key': 'ø'}), ascii(('x', 3.5)))
