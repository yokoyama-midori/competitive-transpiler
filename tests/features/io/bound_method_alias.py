import io

stack = []
push = stack.append
push(1)
push(2)
pop = stack.pop
print(pop(), stack)


def work():
    buf = io.StringIO()
    emit = buf.write
    emit("a")
    emit("b")
    out = io.BytesIO(b"x\ny\n")
    nxt = out.readline
    print(buf.getvalue(), nxt(), nxt(), nxt())
    items = [3, 1, 2]
    srt = items.sort
    srt()
    print(items)


work()
