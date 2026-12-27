# Competitive Transpiler 開発ガイド

初めて読む場合は、[変換パイプライン](architecture.md#変換パイプライン) で全体像をつかみ、[最小の実行例](#開発環境と最小の実行例) で生成された C++ を見る。具体的な機能を一つ追うには [組み込み関数の例](#組み込み関数を追う例) が手がかりになる。

- 変更箇所を探す → [作業別の入口](#作業別の入口)
- 不具合を再現する → [差分テスト](#差分テスト)
- 変換時間・実行時間・メモリ・出力サイズを比較する → [性能測定](#性能測定)
- 変更を検証する → [ランタイム](#ランタイム)・[コード品質](#コード品質)・[ブラウザ版](#ブラウザ版)・[CI](#ci)

コマンドはリポジトリのルートで実行する。変換器内のファイル名は [competitive_transpiler/](../../competitive_transpiler/) からの相対パスで示す。

## 作業別の入口

| やりたいこと・症状 | 最初に見る場所 | 次に確認すること |
| --- | --- | --- |
| Python 構文を既存の構文に書き換える | [passes.py](../../competitive_transpiler/passes.py) の `PASSES` | 前後のパスが期待する AST の形。例は [with_open.py](../../competitive_transpiler/with_open.py) |
| 呼び出し先が想定と違う | [infer.py](../../competitive_transpiler/infer.py) の `resolve_call` と [calls.py](../../competitive_transpiler/calls.py) の `CallTarget` | 同名のローカル変数、別名 import、関数を値として渡す場合を区別する |
| 組み込み関数を追加する | 単項の文字・基数変換は [builtin_ops.py](../../competitive_transpiler/builtin_ops.py)。そのほかは [stdlib.py](../../competitive_transpiler/stdlib.py) の `BUILTINS` → `Infer.ty_Call` → `CodeGen.cg_builtin` | 関数値でも使う場合は [Queries.FUNC_BUILTINS](../../competitive_transpiler/queries.py) と [組み込み関数を追う例](#組み込み関数を追う例) を参照 |
| 標準ライブラリの API を追加する | [libs/](../../competitive_transpiler/libs/) の同じモジュールと [registry.py](../../competitive_transpiler/libs/registry.py) | 引数の束縛・戻り値・C++ 式を登録できるか。新規モジュールは [libs/__init__.py](../../competitive_transpiler/libs/__init__.py) で import する |
| 変数や戻り値の型が合わない | [types.py](../../competitive_transpiler/types.py) の `join`、[inference_model.py](../../competitive_transpiler/inference_model.py) の `Scope`・`FuncInfo` | `None` の絞り込みは [optional.py](../../competitive_transpiler/optional.py)、複数の型にまたがる処理は [unions.py](../../competitive_transpiler/unions.py) |
| 新しい型を導入する | `types.py` の型定義・`join`・`ctype` | 既存のライブラリ型と同様に `LIBS.opaque_type` で表せないかを先に調べる |
| 生成時に呼び出し計画が見つからない | [analysis.py](../../competitive_transpiler/analysis.py) の `seal` と `Infer.ty_Call` | [Union の候補ごとの式](architecture.md#union-の候補ごとに操作を選ぶ) や `iter_elem` が直接扱う `range`・`enumerate`・`zip` で記録したノードを確認する |
| 副作用の順番や回数が違う | [order.py](../../competitive_transpiler/order.py) の `OrderPlan`・`StarOrder` と [codegen.py](../../competitive_transpiler/codegen.py) の `ordered` | 受け手・キーワード・展開元の順序、例外時の中断、短絡を確認する |
| コンテナが別の値に置き換わる、変更が共有されない | [representation.py](../../competitive_transpiler/representation.py) の `borrow_temporary`・`borrows_parameter` | [ハンドルの保持](architecture.md#値の保持と再束縛) と中身の変更を分けて調べる |
| 生成した C++ で定義が見つからない | [runtime_lib.py](../../competitive_transpiler/runtime_lib.py) の `select` と [runtime/ORDER](../../competitive_transpiler/runtime/ORDER) | ヘッダー自体が選ばれていないのか、選択後に定義が削られたのかを分ける |
| `--compact` のときだけ壊れる | [cpp_tokens.py](../../competitive_transpiler/cpp_tokens.py) と [golf.py](../../competitive_transpiler/golf.py) の `golf_stream` | 同じ入力・整数設定で通常出力と比較する。サイズの比較には [tools/size.py](../../tools/size.py) を使う |
| CLI とブラウザで結果が違う | [`__main__.py`](../../competitive_transpiler/__main__.py) と [site/worker.js](../../site/worker.js) | オプションをそろえ、ブラウザが読み込んだ ZIP が最新か確認する |

### 組み込み関数を追う例

`abs(x)` を調べるなら、まず [builtins/abs_round_misc.py](../../tests/features/builtins/abs_round_misc.py) を入力例にする。

1. `stdlib.BUILTINS` に `abs` がある。実際に組み込み関数を指すかは `Infer.resolve_call` で決まる。
2. `Infer.bi_abs` で引数の型から結果の型をどう決めるかを見る。
3. `CodeGen.cg_builtin` の `name == "abs"` で C++ 式を確認する。ライブラリ型には `LIBS.unaries` の登録も使う。
4. `abs(x)` と `map(abs, xs)` は同じ経路とは限らない。後者では `Infer.fn_ret` と `CodeGen.callable_code` も確認する。

標準ライブラリでは、先に [libs/math_lib.py](../../competitive_transpiler/libs/math_lib.py) などの登録例を見る。
登録表で表現できる関数なら、型推論とコード生成の両方に個別の分岐を書く必要はない。

## 開発環境と最小の実行例

Python 3.12 以上と `uv` を使う。変換だけなら C++ コンパイラは不要。差分テストには C++17 対応の
`g++` と、既定では AddressSanitizer が必要。ランタイム索引とブラウザ版の追加依存は各節を参照。

```sh
uv sync --locked --group quality
mkdir -p build
uv run competitive-transpiler tests/features/builtins/print_forms.py -o build/print_forms.cpp
g++ -std=c++17 -O2 build/print_forms.cpp -o build/print_forms
./build/print_forms
```

再現時は変換条件をそろえる。 CLI と差分テストでは既定値が違う。

| 入口 | `--int-overflow` | `--bounds-check` | `--compact` |
| --- | --- | --- | --- |
| CLI / `compile_source` | `wrap` | `off` | 無効 |
| `tests/run_tests.py` | `check` | `check` | 無効 |

ブラウザ版では圧縮が既定で有効。整数の `wrap` は中間結果も含め符号付き 64 ビットに収まることを前提とし、折り返しは保証しない。`check` は範囲外で
`OverflowError`、`promote` は多倍長整数を使う。添字の範囲外で `IndexError` を期待するなら
`--bounds-check=check` にする。まず生成ファイル冒頭のオプションを確認する。

## 差分テスト

Python として自然な書き方をそのまま変換できるかも検証対象になる。既存テストを変換器が扱いやすい等価な式に書き換えると、元の書き方で起きる不具合を検出できなくなる。変換結果が違うときは、入力例を残して変換器側を調べる。

[tests/run_tests.py](../../tests/run_tests.py) は同じ入力を CPython と変換後の C++ で実行し、標準出力・終了コード・
標準エラーの最終行を比較する。標準入力はテストと同名の `.in` に置く。テスト名は
[tests/features/](../../tests/features/) からの拡張子なしの相対パスに対する部分一致。複数指定は OR になる。

```sh
uv run python tests/run_tests.py builtins/print_forms --ref-only -v
uv run python tests/run_tests.py builtins/print_forms --timing
uv run python tests/run_tests.py builtins/print_forms --int-overflow=promote --no-pending --compact
```

`--ref-only` は変換せず CPython の結果だけを見る。`--timing` では変換・C++ ビルド・実行のどこが遅いかを切り分ける。
テスト先頭の `# Transpiler option: --int-overflow=promote` はコマンドラインの整数設定より優先される。

### 未対応機能を実装する

1. `tests/features/pending/<領域>/<名前>.py` に小さな再現例を置く。`--ref-only -v` で出力が安定し、意図した挙動になることを確かめる。
2. 変更前の変換器で失敗理由を確認する。必要なら先頭に `# Expected failure: conversion error` などと書き、別の失敗に変わったことを検出する。
3. 変換器を直し、`--ref-only` を外して同じ例を再実行する。`pending/` では想定した失敗がランナーの成功になる。逆に CPython と一致すると、ランナーは失敗を報告し、次のメッセージを出す。

   ```text
   it now passes. Move it out of pending/ into the same area under features/
   ```

4. このメッセージなら変換器をさらに修正する必要はない。該当例と対応する `.in` を `tests/features/<領域>/` に移し、通常のテストとして再実行する。`expected …, but got …` は失敗の種類が変わっただけで、CPython とはまだ一致していない。

## 性能測定

### どの段階が遅いかを調べる

[差分テスト](#差分テスト) の `--timing` で、Python から C++ への変換、C++ のビルド、生成プログラムの実行を切り分ける。例えばビルドだけが遅ければ、型推論の反復よりも生成コードの量やランタイム選択を先に調べる。

### 変更前後を比較する

[measure_pipeline.py](../../tools/measure_pipeline.py) は変換時間と生成プログラムの実行時間を別々に測る。標準入力が不要で、毎回同じ結果を返す信頼済みのスクリプトだけを渡す。 CPython と生成したバイナリを実行し、正常終了と標準出力のバイト一致を検査する。

```sh
mkdir -p build
PYTHONHASHSEED=0 CXX=g++ uv run python tools/measure_pipeline.py --repeat 7 \
  tests/features/eval_order/call_args.py \
  tests/features/infer/empty_filled_via_call.py \
  tests/features/union/union_list_in_list_append_subtract.py \
  tests/features/builtins/basic.py \
  tests/features/match/basic.py > build/pipeline-before.json
```

この例は引数の評価順、空リストの型の逆伝播、Union、組み込み関数、分岐を含む。調査対象を代表する入力も必要に応じて加える。各入力を `wrap`・境界検査 `off` で通常と圧縮の両方に変換する。変更後は出力先だけを `build/pipeline-after.json` に変える。重い検査と並行して測らない。

1. 条件をそろえる。 同じマシン、Python、コンパイラ、オプション、反復数を使う。`cases` を `path` と `compact` で対応付け、入力と標準出力のハッシュが同じことを確認する。
2. 時間を比べる。 `compile` は変換、`execute` は生成プログラムの実行。中央値 `median_ms` の悪化幅が、変更前の 10% と前後の大きい方の中央絶対偏差 `mad_ms` の 3 倍を両方超えたら、前後を交互に再測定する。
3. サイズとメモリを比べる。 `cpp_bytes` または `peak_python_bytes` が 5% を超えて増えた場合も再確認する。これらは調査の目安で、合否基準ではない。

### 詳細分析：変換のどこで差が出たか

生成内容が変わるはずのない変更で `cpp_sha256` が異なる場合は、生成本文を比較する。このハッシュは冒頭のリポジトリ URL のリビジョンだけを正規化している。`revision` と `changes` で測定対象を確認できるが、`changes` は変換器ディレクトリ内の Git 状態であり、差分本文ではない。

| 項目 | 測っているもの | 注意点 |
| --- | --- | --- |
| `compile` | ウォームアップ後の `compile_source` | Python の起動・ファイル読み込み・試行直前の GC・C++ のビルドは含まない |
| `execute` | ビルド済みのプログラムを一度実行した後の各実行 | プロセス起動・出力回収を含む。短い入力ではアルゴリズムの速度差を判断しにくい |
| `peak_python_bytes` | 別の変換 1 回を `tracemalloc` で追跡したピーク | プロセス全体の常駐メモリではない |
| `phases` | 別試行での前処理 `passes`、推論 `infer`、生成 `generate`、ランタイム選択・整形 `runtime`、圧縮 `compact` | `generate` から `runtime` と `compact` は除外済み。解析結果の確定などは独立計測しないので合計は `compile` と一致しない |

このツールはブラウザ版を計測しない。Pyodide では初回の読み込み・起動と、初期化後の変換時間を分けて測る。

### 詳細分析：型推論の反復を調べる

`infer` が遅くなったら、まず反復回数 `rounds` が増えたのか、各反復が遅くなったのかを分ける。`phases` の `round_1` 以降と `final` は `infer` の内訳なので、合計に再加算しない。`rounds` は [最終解析](architecture.md#条件を保留する理由と最終解析) を含まない。

`changes_by_round` は別試行で、各反復の前後で `raw` が変わったモジュール・関数内の変数と、呼び出し有無・仮引数型・戻り値型が変わった関数を数える。式や分岐の内部状態は数えないため、変化ゼロだけで反復を省略できるとは判断しない。

## ランタイム

[runtime/](../../competitive_transpiler/runtime/) のヘッダーは単体でもコンパイルできるようにする。出力への組み込みは二段階。

1. ファイルの選択。 `runtime/ORDER` が連結順と選択条件を決める。`optional` の自動選択だけでは、複数ファイルが同名のオーバーロードを持つ場合を区別できない。`triggers=`、先頭の `#include`、`LIBS.module(..., runtime=...)` による明示指定を確認する。
2. 定義の選択。 [runtime_index.py](../../competitive_transpiler/runtime_index.py) の `prune` は [runtime/INDEX](../../competitive_transpiler/runtime/INDEX) を使って参照をたどる。索引がない、または `ORDER` やヘッダーの内容と一致しない場合は、この削除処理を省略する。変換に成功しても索引が最新とは限らない。

ヘッダー変更時は整形後に索引を生成し、索引の差分も含める。`ORDER` だけを変更した場合も再生成する。
[生成ツール](../../tools/build_runtime_index.py) は `clang++-20` と `/usr/lib/llvm-20/lib/libclang.so` を使う。
Ubuntu では `clang-20` と `libclang-20-dev` が必要で、`quality` グループの Python バインディングだけでは足りない。

```sh
clang-format -i -- competitive_transpiler/runtime/*.h
clang-format --dry-run --Werror -- competitive_transpiler/runtime/*.h
uv run --locked --group quality python tools/build_runtime_index.py
uv run --locked --group quality python tools/build_runtime_index.py --check
```

## コード品質

Ruff の整形時の目標行長は 80 文字。行長を検査する `E501` と `W505` は有効にしていないため、コード・コメント・docstring が 80 文字以内に収まることを CI が保証するわけではない。既存の docstring は Google 形式で検査するが、すべての関数に docstring を要求してはいない。
型検査は Pyright の standard。対象は変換器、開発ツール、テストランナーで、機能テストの入力や競技の解答は対象外。
設定は [pyproject.toml](../../pyproject.toml) を参照。以下はソースを書き換えない検査。

```sh
uv run --locked --group quality ruff check
uv run --locked --group quality ruff format --check
uv run --locked --group quality --with matplotlib pyright
```

`--with matplotlib` は [レポート生成ツール](../../tools/librarychecker_report.py) の import を型検査で解決するための指定。Library Checker 自体は実行しない。

Python の整形を適用するには `uv run --locked --group quality ruff format <対象ファイル>` を使う。C++ は Google C++ Style Guide を基本とし、ヘッダーの整形手順は [ランタイム](#ランタイム) を参照。

## ブラウザ版

[site/index.html](../../site/index.html) が画面、[site/worker.js](../../site/worker.js) が Pyodide 上で変換器を呼ぶ Worker。
[site/editor/](../../site/editor/) はエディタのビルド入力。変換器を変更したら Node.js と npm がある環境で次を実行する。

```sh
uv run python tools/build_site.py
uv run python -m http.server 8000 --bind 127.0.0.1 --directory build/site
```

[ビルド処理](../../tools/build_site.py) は `build/site/` を作り直し、変換器の ZIP とエディタのバンドルを生成する。
編集するのは `site/` と変換器のソースで、生成先ではない。`http://127.0.0.1:8000/` を開く。
ローカルに Pyodide がない場合は CDN を使うため、初回の読み込みにはネットワーク接続が必要になる。

## CI

| Workflow | 実行条件と役割 |
| --- | --- |
| [Python Quality](../../.github/workflows/python-quality.yml) | 対象ファイルの push・PR、または手動。Ruff と Pyright を実行。変換結果は検証しない |
| [Features](../../.github/workflows/features.yml) | 手動。領域別の差分テスト、ランタイム索引とヘッダー単体の検査。既定では整数の `check` と `promote` を検証 |
| [Portability](../../.github/workflows/portability.yml) | `main` などの対象変更時、または手動。異なる OS・コンパイラでの互換性を検証 |
| [Pages](../../.github/workflows/pages.yml) | `main` の対象変更時、または手動。ブラウザ版をビルドして公開 |
| [Size](../../.github/workflows/size.yml) | 手動または Features から任意で呼び出す。wrap・promote それぞれで通常出力と `--compact` のサイズを比較 |
| [Library Checker](../../.github/workflows/librarychecker.yml) | 手動。[解答](../../tests/librarychecker/solutions/) を変換し、公式テストケースで正しさを検証 |
| [Bench](../../.github/workflows/bench.yml) | 手動。選んだケースで実行時間を測定。全ケースの正しさを保証するものではない |

GitHub CLI で Features を手動実行する例。`--ref` はリモートにあるブランチを指定し、省略すると既定ブランチが対象になる。以下の 2 コマンドはリモートのブランチ先端とローカルの `HEAD` が一致している場合に同じコミットを指す。

```sh
gh workflow run features.yml --ref "$(git branch --show-current)"
gh run list --commit "$(git rev-parse HEAD)"
```

一覧で対象コミットの Features の実行 ID を確認し、`gh run watch <実行ID> --exit-status` で結果を確認できる。Python Quality の成功だけでは差分テストの成功を意味しない。
