try:
    raise InterruptedError('interrupted')
except InterruptedError as e:
    print(type(e).__name__, str(e), e.args)

try:
    raise InterruptedError
except OSError as e:
    print(type(e).__name__, str(e), e.args)

class MyInterrupted(InterruptedError):
    pass

try:
    raise MyInterrupted('subclass')
except InterruptedError as e:
    print(str(e))
try:
    raise InterruptedError(4, 'Interrupted system call')
except OSError as e:
    print(type(e).__name__, str(e), e.args)
