class AppError(Exception):
    pass


class ParseError(AppError):
    def __init__(self, line, msg):
        super().__init__(msg)
        self.line = line
        self.msg = msg


class LimitError(ValueError):
    def __init__(self, limit):
        self.limit = limit

    def __str__(self):
        return f"limit {self.limit} exceeded"


def parse(tokens):
    out = []
    for i, t in enumerate(tokens):
        if not t.isdigit():
            raise ParseError(i + 1, "bad token " + t)
        n = int(t)
        if n > 100:
            raise LimitError(100)
        out.append(n)
    if not out:
        raise AppError("empty", 0)
    return out


for toks in [["1", "2"], ["1", "x"], ["500"], []]:
    try:
        print(parse(toks))
    except ParseError as e:
        print("parse", e.line, e.msg, e, e.args)
    except LimitError as e:
        print("limit", e.limit, e, e.args)
    except AppError as e:
        print("app", e, e.args)

try:
    raise ParseError(7, "seven")
except AppError as e:
    print("as base", e, type(e).__name__)
except Exception:
    print("no")

try:
    raise LimitError(3)
except ValueError as e:
    print("as builtin", e)

try:
    raise AppError("a", 1)
except (ValueError, AppError) as e:
    print("tuple", e)
