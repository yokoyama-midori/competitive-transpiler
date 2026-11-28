# どこからも読まれない lambda の代入（関数の中、if の中を含む）は、取り除かれる。読まれるものは残る（yukicoder no3645 由来）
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
