# sys.argv: 引数なしで実行したとき、長さは 1（argv[0] は、CPython ではスクリプト、C++ では実行ファイルの名前なので、表示しない）。yukicoder no0047、no2621、no5020 由来
import sys
print(len(sys.argv), "LOCAL_DEBUG" in sys.argv, len(sys.argv) == 2)
args = sys.argv
print(len(args), type(args[0]) is str, sys.argv[1:])
if len(sys.argv) > 1:
    print(sys.argv[1])
