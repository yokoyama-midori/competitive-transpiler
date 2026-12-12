# Unused lambda assignments (including inside functions and if blocks) are removed; used ones remain
import sys
class K:
    def run(self):
        unused = lambda: 1
        return 7
if 1:
    inp = lambda: sys.stdin.readline().strip()
    II = lambda: int(inp())
    MII = lambda: map(int, inp().split())
    LII = lambda: list(MII())
def main():
    dead = lambda x: x + 1
    live = lambda x: x * 2
    print(live(3), K().run())
main()
