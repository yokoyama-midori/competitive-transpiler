# 期待する失敗: 変換エラー
# 標準ライブラリだが、変換器が未対応のモジュール。CPython では import が成功するので、本体が動く
try:
    import decimal
except ImportError:
    decimal = None

print(decimal is not None)
