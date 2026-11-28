# 期待する失敗: 出力の差
# 変換器の現在の動作: sys.argv は使えるが、argv[0] が違う（CPython ではスクリプトのパス、C++ では実行ファイルのパス）ので、表示すると出力が一致しない
import sys
print(sys.argv)
