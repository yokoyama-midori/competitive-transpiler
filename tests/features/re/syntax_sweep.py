import re

patterns = [
    r"abc", r"a.c", r"a.*c", r"a.*?c", r"a+", r"a*", r"a?", r"a{2}", r"a{2,}", r"a{,2}", r"a{1,3}?", r"(ab)+", r"(a|b)*c",
    r"(?:ab)+", r"(a)(b)?", r"^abc", r"abc$", r"^$", r"\bfoo\b", r"\Bo", r"\d+", r"\D+", r"\w+", r"\W+", r"\s+", r"\S+",
    r"[abc]+", r"[^abc]+", r"[a-c]+", r"[a-c-]+", r"[\d-]+", r"[]a]+", r"[^]a]+", r"[\w.]+", r"(\w)\1", r"(?P<x>\w)(?P=x)",
    r"(?P<first>\w+) (?P<second>\w+)", r"foo(?=bar)", r"foo(?!bar)", r"(?<=foo)bar", r"(?<!foo)bar", r"(a)|(b)", r"(a*)*", r"(a*)+",
    r"(a|ab)(c|bcd)(d*)", r"x*", r"(?i)abc", r"(?i:a)b", r"a(?#comment)b", r"\.", r"\\", r"\x41", r"\101", r"[\x41-\x43]+", r"\A\w+\Z",
    r"(\d+)-(\d+)-(\d+)", r"((a)(b))", r"(a(b(c)))", r"a|b|c", r"|a", r"a|", r"()", r"(?:)", r"\t", r"[\t ]+", r"\$", r"a{0}", r"a{,}",
    r"(?s).+", r"(?m)^b", r"(?x) a b # c", r"[a-z]+(?:\d+)?", r"(\w+)@(\w+)\.com", r"<.*?>", r"<.*>", r"(.)\1{2}", r"^(?:(\d+)|(\w+))$",
]
subjects = ["abc", "aabbcc", "abcabc", "foobar", "foobaz", "barfoo", "xyz", "", "a", "aaa", "ab", "abcd", "hello world", "foo bar",
            "12-34-56", "a.b", "a\\b", "A", "ABC", "aBc", "x1y22z333", "line1\nline2", "<a><b>", "user@host.com", "aab", "bbb", "  \t ", "a1"]


def show(m):
    if m is None:
        return "-"
    return f"{m.span()}{m.groups()}{m.group()!r}"


for p in patterns:
    for s in subjects:
        print(repr(p), repr(s), show(re.match(p, s)), show(re.search(p, s)), show(re.fullmatch(p, s)))
