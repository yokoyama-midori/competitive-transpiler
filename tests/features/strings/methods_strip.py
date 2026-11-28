for s in ["  a  ", "a  ", "  a", "a", "", "   ", "\t a \n", " a b "]:
    print(f"{s!r}", f"{s.strip()!r}", f"{s.lstrip()!r}", f"{s.rstrip()!r}")
