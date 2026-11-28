"""呼び出し（`Call` ノード）が何を呼ぶかの解決結果。

型推論とコード生成は、どちらも同じ `Infer.resolve_call` の結果を見て分岐する。
判定の条件（クラス名か、標準ライブラリか、ユーザーの関数か、組み込みか、メソッドか）を 1 か所に置くことで、
片方だけを変えて食い違うことを防ぐ。
"""

from __future__ import annotations

from dataclasses import dataclass

# 呼び出しの種類
CLASS = "class"            # クラス名の呼び出し（インスタンスの生成）。ref は ClassInfo
NATIVE = "native"          # 標準ライブラリの関数。ref は "math.sqrt" のようなパス
OPEN_STDIN = "open_stdin"  # open(0) など、標準入力を開く呼び出し
USER = "user"              # def で定義した関数。ref は FuncInfo
BUILTIN = "builtin"        # 組み込み関数。ref は関数名
METHOD = "method"          # メソッドの呼び出し（obj.f(...)）
VALUE = "value"            # 変数や引数に入っている関数の呼び出し（op(a, b)）
SUPER = "super"            # super().method(...)。ref はメソッド名
EXCEPTION = "exception"    # 組み込みの例外の生成（ValueError("msg")）。ref は例外の型名


@dataclass(frozen=True)
class CallTarget:
    kind: str
    ref: object = None
