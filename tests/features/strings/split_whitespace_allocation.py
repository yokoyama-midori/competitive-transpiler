samples = [
    "",
    " \t\n\r\v\f",
    "word",
    "  word  ",
    "left right",
    "\talpha\r\nbeta\v\fgamma  ",
    "a\x00b c",
    " ".join(["x"] * 100),
]
for sample in samples:
    parts = sample.split()
    print(len(parts), parts)
    if parts:
        parts.append("extra")
        print(parts[-1], len(parts))
