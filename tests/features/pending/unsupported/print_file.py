# 期待する失敗: 変換エラー
# 変換器の現在のエラー: print の file は sys.stdout か sys.stderr のみ対応
import sys
print("x", file=sys.stdin)
