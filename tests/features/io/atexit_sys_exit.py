import atexit
import sys

def report():
    print("exit handler")

handler = atexit.register(report)
handler()
sys.exit(7)
