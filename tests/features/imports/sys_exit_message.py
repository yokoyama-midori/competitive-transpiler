# sys.exit に文字列を渡すと、標準エラー出力に書いて、終了コード 1 で終わる
import sys

print("before")
sys.exit("fatal error")
print("not reached")
