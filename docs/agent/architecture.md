# Python から C++17 への変換の仕組み

この変換器は、競技プログラミングで使う Python スクリプトを、必要なランタイムを含む単一の C++17 ソースに変換する。C++ のビルドと実行は変換器の外で行う。変更箇所の逆引き、実行例、検証方法は [開発ガイド](development.md) を参照。

## 設計原則

Python のコードから C++ の宣言や式を作るには、ソースに直接書かれていない情報が必要になる。例えば、次の `items` は何型のリストか。`put` には何を渡せば、最後に `7` が表示されるか。

```python
def put(xs, value):
    xs.append(value)

items = []
put(items, 7)
print(items[0])
```

- 推論は、プログラム全体から変換に必要な型や呼び出し先を決める。`[]` だけでは要素型は分からない。呼び出し先の `append` まで調べると、整数を格納することが分かる。
- 生成は、確定した情報を使って Python の挙動を保つ。 整数のリストだと分かっても、中身を複製して関数に渡すと `items` は空のままになる。呼び出し元と同じリストを操作する C++ が必要になる。

推論と生成が別々に呼び出し先や型を決めると、検査した操作と実際に出力する操作が食い違う。そこで、推論の結果を生成側が読み取る境界を設けている。

## 変換パイプライン

[CLI](../../competitive_transpiler/__main__.py) と [ブラウザ版](../../site/worker.js) の共通の入口は [compiler.py](../../competitive_transpiler/compiler.py) の `compile_source`。一つの例を追うときはここから始める。

```text
Python ソース
  ↓ ast.parse          構文を表す木（AST）を作る
  ↓ run_passes         複雑な構文を単純化し、後段に必要な情報を残す
  ↓ Infer.run          変数・式・関数の型と呼び出し先を調べる
  ↓ AnalysisResult.seal  生成側から読める形に解析結果をまとめる
  ↓ CodeGen.generate   ユーザーコードを生成し、ランタイムを選択・連結して必要なら圧縮する
  ↓ compile_source     変換条件と元ソースをコメントで付ける
単独でビルドできる C++17 ソース
```

AST は推論後も使う。例えば、呼び出しの書かれた順序は AST から、どの関数を呼ぶかは解析結果から得る。すべてを別の中間表現に変換するわけではない。

## AST の前処理

同じ意味を既存の構文で表せるなら、推論と生成にそれぞれ特殊処理を追加するより、先に書き換える方が両者の扱いをそろえやすい。例えば `match` は [match_desugar.py](../../competitive_transpiler/match_desugar.py) で書き換える。元の構文が推論側に見当たらないときは、まず [PASSES](../../competitive_transpiler/passes.py) を実行順にたどる。

- パスの順序：`requires` と `ensures` は期待する入力と出力の説明。`check_order` が検査するのは `after` の順序制約で、実際の AST の形ではない。
- 名前の衝突：書き換えで導入する一時名は [NameGen.fresh](../../competitive_transpiler/names.py) で作る。後段が特別扱いする名前の作成元と読み手は同ファイルの `MARKERS` を参照。
- ノードと付随情報：[PassFacts](../../competitive_transpiler/passes_facts.py) はクラスのフィールド情報や型ヒントなどを後段に渡す。例えば `generic_container_hints` はノード ID がキー。同じ形のノードを作り直しても ID は変わるため、置換先でもヒントが必要なら対応表も更新する。

### 同じ名前でも同じ変数とは限らない

`x = input(); n = int(x); x = n * 2; print(x)` では前半の `x` は文字列、後半の `x` は整数として扱える。[webs.py](../../competitive_transpiler/webs.py) は代入と、その値を読み取る箇所をグループ化する。別々の代入が同じ読み取りに到達する場合は分割できない。宣言を列挙するときは、分割後の変数も含む `Scope.all_vars()` を使う。

## 型システム

[types.py](../../competitive_transpiler/types.py) の内部型は、式が取り得る値を変換器の中で表すもの。リストなら要素型、辞書ならキーと値の型を内側に持つ。以下の Python 表記は値の種類を示すもので、型注釈が必須という意味ではない。

| Python での型 | 内部型の例 | `ctype` が返す C++ 型の例 |
| --- | --- | --- |
| `int` | `INT` | `rt::Int` |
| `float`、`bool`、`str` | `FLOAT`、`BOOL`、`STR` | `double`、`bool`、`rt::Str` |
| `NoneType` | `NONE` | `rt::NoneType` |
| `list[int]` | `TList(INT)` | `rt::List<rt::Int>` |
| `dict[str, int]` | `TDict(STR, INT)` | `rt::Dict<rt::Str, rt::Int>` |
| `int` または `None` | `TOpt(INT)` | `std::optional<rt::Int>` |
| `int` または `str` | `TUnion` の候補が `INT` と `STR` | `rt::UnionValue` に候補の型を列挙 |

未確定と `None` は違う。 `[]` の初期の型 `TList(BOTTOM)` は、リストであることは分かるが要素型はまだ不明という意味。`[None]` には実際に値があり、要素型は `NONE`。`BOTTOM` は実行時の値ではなく、そのまま C++ の型名にはできない。

### 複数の情報を一つの型にまとめる

同じ変数に複数の代入が届く場合や、同じ関数が異なる引数で呼ばれる場合、推論側は `join` で両方を表せる型を求める。

- `join(BOTTOM, INT)` は `INT`。空リストに整数を追加すると、未確定だった要素型を整数で埋められる。
- `join(NONE, INT)` は `TOpt(INT)`。値がない場合を含む型を Optional として扱う。クラスのインスタンスは空の参照でも `None` を表せるため別扱いになる。
- 複数の型を候補として残すのが Union。どこに Union を作れるかは、推論の文脈に応じて `join` に渡す引数で決まる。CLI の設定ではない。

例えば `a = TList(INT)` と `b = TList(STR)` を統合するとき、既存の整数リストをそのまま文字列も入るリストとして渡すことはできない。`join(a, b)` は `JoinError` になる。次の二つは、何が異なる型を取り得るかが違う。

- `join(a, b, elem_union=True)`：一つのリストの中に、整数と文字列の両方を格納できる。要素の型が Union になる。
- `join(a, b, union=True)`：通常の統合ができない場合に、整数リストと文字列リストを別々の候補として残す。リスト全体の型が Union になる。

### 変数の格納型と式型

```python
x = int(input()) if input() else None
if x is not None:
    print(x + 1)
```

変数 `x` は整数と `None` の両方を保持できる必要がある。この格納型は `TOpt(INT)`。一方、`x + 1` に到達したときの `x` は必ず整数なので、この位置で `x` を読む式の型は `INT` になる。分岐内で型を絞り込んでも、変数の宣言に使う型まで変わるわけではない。

[Var](../../competitive_transpiler/inference_model.py) は推論した型 `raw` と注釈 `ann` を分けて持つ。`ty` は `fill_holes` で未確定部分を注釈から補った型。生成時は `ctype` が内部型を C++ の型名に写す。例えば整数は共通して `rt::Int` となり、整数モードによる表現の違いは [ランタイム](#ランタイムの値表現) が引き受ける。

## 型推論

### 呼び出し元と呼び出し先を行き来する理由

冒頭の `put(items, 7)` をソース順に一度だけ調べても、呼び出し側で `items[0]` の型を決める時点では `put` の解析結果がそろっているとは限らない。[Infer.run](../../competitive_transpiler/infer.py) はモジュールと呼び出される関数を `analyze_all` で繰り返し調べる。

1. `items = []` から `TList(BOTTOM)` を得る。`call_user` は実引数を仮引数に対応付け、`xs` にリスト、`value` に整数という情報を渡す。
2. 関数本体の `xs.append(value)` から `xs` の要素型が整数だと分かる。
3. 次に呼び出しを調べるとき、同じリストを参照する `items` にも要素型を戻す。これが `call_user` の `is_shared_ref` と `refine` による逆伝播。戻り値がなくても呼び出し元の型が変わる。
4. `items[0]` が整数だと分かる。新しい情報が得られなくなるまで反復する。

### 条件を保留する理由と最終解析

`x is None` は、`x` の型によっては実行せずに真偽を決められる。例えば `x` が必ず整数なら、真の側は検査も出力も不要になる。型がまだ分からない段階で両方を解析すると、実際には通らない側の代入や未対応の操作まで推論に影響し得る。

そこで `record_static_cond` は、型情報を待てば判定できる可能性のある条件で、いったん両側の解析を保留する。型が変化しなくなっても保留が残った場合は、待ち続けても情報が増えない。`open_pending` を有効にして、なお判定できない条件の両側を解析する。実行時の入力次第で結果が変わる通常の分岐まで一律に保留するわけではない。

反復中に得た式型には、仮引数や戻り値がまだ未確定だった時点の情報が混じり得る。収束後は `final` を有効にして `expr_types` を空にし、確定した情報でもう一度解析する。ここで生成に使う式型や呼び出し先を記録し、最終検査を行う。これは型を収束させる反復とは別の処理である。

## 解析結果

[AnalysisResult.seal](../../competitive_transpiler/analysis.py) は推論器の内部状態から、生成に必要な情報を読み取り専用の索引にまとめる。生成側に推論器そのものは渡さない。

| 知りたいこと | 参照先 |
| --- | --- |
| この式をこの位置で読んだときの型 | `analysis.expr_types[id(式)]`。分岐で絞り込まれると変数の格納型とは異なる |
| この名前が指す変数 | `Queries.var_of`。読み書きの別と変数分割を考慮する |
| この呼び出しの対象、引数の対応、結果型 | `analysis.calls[呼び出しノード]` の `CallPlan` |
| `+=` などの処理 | 書き換えた文は `aug_extend`、それ以外の演算結果型は `aug_results` |

[Queries](../../competitive_transpiler/queries.py) は名前解決やメソッド検索など、推論中と生成中に共通する読み取り専用の処理をまとめる。例えば [イテラブルの要素型](../../competitive_transpiler/iterable_types.py) を調べる規則は共有するが、`__iter__` の利用登録は推論中だけ行い、生成中は確定した戻り値を読む。

読み取り専用の索引でも、値まで凍結されているわけではない。AST、スコープ、関数定義は同一性を保つため共有する。確定後は元の表も共有オブジェクトも変更しない。生成に必要な情報が不足するなら、AST に期待型を書き込んだり推論を再開したりせず、どのノードについて最終解析で記録すべきかを調べる。

## コード生成

[CodeGen](../../competitive_transpiler/codegen.py) は AST の文や式をたどり、解析結果から宣言や演算を選ぶ。例えば `put(items, 7)` では、`cg_user_call` が確定した仮引数型と対応する実引数から C++ の呼び出し式を作る。生成時の一時名や出力バッファは生成側が管理する。

### 呼び出し先と引数の対応

同じ `f(x)` でも、ユーザー定義関数、変数に入った関数、組み込み関数、クラスの構築などで出力が異なる。`Infer.resolve_call` が [呼び出し先の種別](../../competitive_transpiler/calls.py) を決め、`CallPlan` に呼び出し先、引数の束縛、結果型、必要なら `*` の展開計画をまとめる。ユーザー定義関数は名前だけでなく定義の ID で区別する。`cg_resolved_call` はその結果を読み、同名の関数を探し直さない。

組み込み関数には `abs(x)` のような直接呼び出しと、`map(abs, xs)` のように関数を値として渡す経路がある。共有できる規則は [単項変換表](../../competitive_transpiler/builtin_ops.py) などにまとめる。標準ライブラリも [登録表](../../competitive_transpiler/libs/registry.py) で引数・結果型・生成式を一緒に定義できる。個別処理の探し方は [開発ガイド](development.md#組み込み関数を追う例) を参照。

### Union の候補ごとに操作を選ぶ

`x` が整数リストまたは文字列のとき、`len(x)` の結果はどちらも整数だが、長さを求める操作は対象の型に依存する。ここでいう分岐は、ソースに書かれた `if` ではなく、実行時に値がどの候補に属するかによる分岐である。

[unions.py](../../competitive_transpiler/unions.py) は、型別に処理する操作について候補ごとに式を複製し、対象の型を絞って解析する。`cg_call` は元の式の `union_memo` を先に調べ、各候補の呼び出し計画を使う。そのため、元の式に単一の `CallPlan` がない場合もある。任意の `f(x)` を自動で候補数だけ展開するわけではない。

## ランタイムの値表現

ランタイムは生成した C++ から呼ぶ型や関数の集まり。Python のすべての値を同じ形式で包むのではなく、整数なら整数演算ができる型、可変コンテナなら中身を共有できる型を使う。

```python
a = [1, 2]
b = a
b.append(3)
print(a)  # [1, 2, 3]
b = [4]
print(a)  # [1, 2, 3]
```

`a` と `b` が持つのは、要素の格納場所を指す小さな値（ハンドル）。`b = a` はハンドルをコピーする。`append` は共有先を変更し、最後の代入は `b` が指す先だけを変える。

```text
b = a の後             b.append(3) の後       b = [4] の後
a ─┬→ [1, 2]           a ─┬→ [1, 2, 3]        a ─→ [1, 2, 3]
b ─┘                   b ─┘                   b ─→ [4]
```

| 値の種類 | C++ での表現と共有の仕方 |
| --- | --- |
| 数値・文字列 | C++ の値として保持する。`b = a` の後で `b += ...` としても `a` は変わらない。整数は既定で [64 ビット整数](../../competitive_transpiler/runtime/int_arith.h)、`--bigint` で [多倍長整数](../../competitive_transpiler/runtime/bigint.h)。文字列は [rt::Str](../../competitive_transpiler/runtime/prelude.h) |
| リスト・辞書・集合 | [List](../../competitive_transpiler/runtime/list.h) と [Dict](../../competitive_transpiler/runtime/dict.h) は `std::shared_ptr` で格納先を共有する。[Set](../../competitive_transpiler/runtime/set.h) は内部に `Dict` を持つ |
| 固定長タプル | `std::tuple`。タプルをコピーしても要素がリストなら、そのリストの中身は共有される |
| ユーザー定義クラスのインスタンス | `std::shared_ptr` で同じインスタンスを参照する |
| Union | [UnionValue](../../competitive_transpiler/runtime/union.h) が `std::variant` で候補のうち一つの値を保持する |

## Python の意味論の維持

### 評価順と例外

`sub(mark(1), mark(2))` で `mark` が引数を表示して返すとする。C++ の関数引数の評価順に任せると `2` → `1` と表示され得る。Python では `mark(1)` → `mark(2)` → `sub` の順で各一度だけ評価し、最初の呼び出しが例外を送出したら後の二つは実行しない。

[OrderPlan](../../competitive_transpiler/order.py) は評価順を守るために一時変数が必要な位置を選び、`CodeGen.ordered` が順に値を確保する。同じ式が二度書かれていても別の評価として扱う。短絡演算や条件式では、選択された場合だけ実行する処理を分岐の外に出さない。

引数を評価する順と仮引数に対応付ける順は別。 `f(b=g(), a=h())` では仮引数が `(a, b)` でも `g()` が先。`check_keywords` は並べ替えで評価順が問題になる場合に変換を拒否する。動的な `*` 展開では `StarOrder` が受け手・展開元・キーワードの順序や、展開元の保持と個数検査を決める。

### 値の保持と再束縛

`f(a, replace_a())` で `replace_a()` が名前 `a` に別のリストを代入するなら、最初の引数は代入前のリストでなければならない。変数 `a` 自体への C++ 参照を覚えるだけでは、代入後のリストを見てしまう。そこで評価時点のハンドルを値で保持する。中身を複製すると、今度は同じリストへの変更が見えなくなる。

[Representation](../../competitive_transpiler/representation.py) は、一時変数で参照を借りられるかを `borrow_temporary`、仮引数を参照渡しにできるかを `borrows_parameter` で別々に決める。`const` 参照で固定されるのはハンドルで、参照先の中身ではない。[再束縛のテスト](../../tests/features/eval_order/container_parameter_binding.py) を参照。

## C++ 出力の構築

ランタイムは出力の先頭に置くが、必要な定義はユーザーコードを生成した後に選ぶ。例えば同じ Python の演算でも、型や整数モードに応じて生成する C++ の補助関数が変わるためである。

1. [cpp_tokens.scan](../../competitive_transpiler/cpp_tokens.py) で生成コードを読み、`roots()` で参照される名前を得る。
2. [runtime_lib.select](../../competitive_transpiler/runtime_lib.py) が名前と明示的な要求を合わせてヘッダーを選び、[ORDER](../../competitive_transpiler/runtime/ORDER) に従って並べる。
3. `runtime_text` が [runtime_index.prune](../../competitive_transpiler/runtime_index.py) で到達しない定義を除き、整数・境界検査の設定に応じてプリプロセッサ分岐を処理する。ここまでは通常出力でも行う。
4. 圧縮時だけ、ランタイムと生成コードのトークン列を連結して [golf_stream](../../competitive_transpiler/golf.py) に渡す。最後に `compile_source` が変換条件と元ソースのコメントを付ける。

通常出力でも定義が欠けるなら、参照名 → 選択ファイル → 残った定義の順に確認する。ヘッダーの編集後は [索引の再生成](development.md#ランタイム) も確認する。
