for s in ["Hello World", "abc", "ABC", "a1B2 c3!", "", "MiXeD cAsE"]:
    print(f"{s!r}", s.upper(), s.lower(), s.upper().lower() == s.lower())
