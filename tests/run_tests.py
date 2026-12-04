"""機能ごとのテストランナー。

tests/features/*.py を 1 本ずつ、次の手順で検証する（差分テスト）:
  1. competitive_transpiler で C++ に変換し、g++ でビルドする
  2. 同じソースを CPython で実行する
  3. 標準出力、終了コード、標準エラーの最終行（例外名とメッセージ）を比べる

- 入力が必要なテストは、同名の .in ファイルを標準入力に渡す。
- テストは、Python と同じ挙動を示すことの確認だけに使う。テストの中身は、変換器の都合で書き換えたり消したりしない。
- 「まだ対応していない」「Python では動くが、失敗することを想定している」テストは、パスで区別する:
  features/pending/ の下に置く。pending/ のテストは、失敗することを期待して実行し、
  通ったときは失敗として知らせる（features/ の同じ領域へ移すため）。理由は、コメントに書いてよい。
- pending/ のテストは、先頭のコメントに「# 期待する失敗: 種類」と書ける。書いてあるときは、失敗の種類が
  一致しないと、失敗として知らせる（変換エラーを期待したテストが g++ の失敗に変わった、などを見つけるため）。
  種類は、変換エラー（変換器が CompileError を出す）、ビルド失敗（生成した C++ を g++ がコンパイルできない）、
  内部エラー（変換器の例外）、出力の差（標準出力、終了コード、エラーの最終行のどれかが CPython と違う）、
  時間切れのどれか。書いていないテストは、どの種類の失敗でも期待どおりとみなす。

- テストの先頭のコメント（最初の 10 行）に「# 変換のオプション: --int-overflow=promote」と書くと、そのテストだけ、その値で変換する
  （コマンドラインの --int-overflow より優先する）。多倍長整数のテストなど、既定（check）では通らないものに使う。

perf/ のテストは、実行時間を測るので、ほかのテストが終わってから、1 件ずつ実行する（並列の負荷で、CPython 側が時間切れになるのを避ける）。

結果キャッシュ（--no-cache で無効）:
  変換は毎回行う。生成された C++ が、前に PASS したときと同じなら、g++ のビルドと 2 つの実行を省き、
  保存した PASS を再利用する（トランスパイラを変更しても、C++ が変わらないテストはビルドしない）。
  キーは、生成された C++、Python のソース、.in、ビルドのコマンド行、ランタイム、g++ と CPython の版などのハッシュ。
  保存するのは PASS だけなので、キャッシュは「同じ入力で通った」ことの再現にしかならない。
  時刻、乱数、環境変数、ファイルなどに触れるテストは、結果が入力だけで決まらないので、キャッシュしない。
  保存先は .cache/run_tests/（14 日使われなかった項目は削除する）。

使い方: uv run python tests/run_tests.py [名前の一部 ...] [-j 並列数] [-v] [--no-cache] [--ref-only]

  --ref-only: テストを CPython だけで実行する（変換器は使わない）。テストを書いた直後に、
              出力が毎回同じで、意図した動作になっていることを確かめるために使う。
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from competitive_transpiler import CompileError, compile_file  # noqa: E402
from result_cache import ResultCache, base_fingerprint  # noqa: E402
from competitive_transpiler.errors import Diagnostics  # noqa: E402
from competitive_transpiler.runtime_lib import runtime_text, select  # noqa: E402
from pch import INCLUDE_RE, PchPool  # noqa: E402
from progress import Progress  # noqa: E402

FEATURES = ROOT / "tests" / "features"
CXX = ["g++", "-std=c++17", "-w"]
if shutil.which("mold"):
    CXX.append("-fuse-ld=mold")  # リンクが、GNU ld より速い。なければ、既定のリンカー

# プリコンパイル済みヘッダー（tools/pch.py）。作れなかった組のテストは、ランタイムを各ファイルに埋め込んでビルドする。
PCH_POOL: PchPool | None = None  # main が作る（使う機能の組ごとに、PCH を作る）
INT_OVERFLOW = "check"  # --int-overflow: 変換器に渡す、整数の桁あふれの扱い
BOUNDS_CHECK = "check"  # --bounds-check: 変換器に渡す、添字の範囲の検査
EMBED_ALL = False  # --embed: すべてのテストを、埋め込み版でビルドする
SANITIZE = "address"  # --sanitize: g++ のサニタイザー（perf/ は実行時間を測るので、常に none）

# ---- 結果キャッシュ
CACHE_DIR = ROOT / ".cache" / "run_tests"
CACHE_FORMAT = "1"  # 保存する内容の意味（キーの構成など）を変えたら上げる
HARNESS = "1"       # 合否の判定のしかた（比べる項目など）を変えたら上げる
RUN_TIMEOUT = 20
# 結果が入力だけで決まらない（時刻、乱数、環境変数、ファイル、プロセスなど）ことを示す語。コメント行は見ない。
NOCACHE_RE = re.compile(
    r"\b(time|random|datetime|os|subprocess|threading|socket|argv|environ|getenv|open(?!\(0\))|tempfile|pathlib)\b")
CACHE: ResultCache | None = None  # main が作る（--no-cache のときは None）
CACHE_HITS: set[str] = set()
PENDING_FAILED: set[str] = set()  # pending/ のうち、期待どおり失敗したもの
CACHE_LOCK = threading.Lock()
STOP = threading.Event()  # 最初の失敗で止める（--keep-going で無効）。立つと、まだ始めていないテストは、実行しない
FAIL_FAST = True

# --timing 用: テストごとの、段階別の所要時間（秒）。実行を始めたテストだけが入る。
TIMES: dict[str, dict[str, float]] = {}
TIMES_LOCK = threading.Lock()


def last_line(s: str) -> str:
    lines = [ln for ln in s.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def rel_name(path: Path) -> str:
    return path.relative_to(FEATURES).with_suffix("").as_posix()


def sanitize_flags(kind: str) -> list[str]:
    if kind == "none":
        return []
    return [f"-fsanitize={kind}", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer", "-g"]


def without_sanitizer_warnings(text: str) -> str:
    """Drop the warnings that AddressSanitizer prints when the program switches stacks.

    ASan does not support makecontext/swapcontext and writes these lines to stderr.
    They are not part of the program output, and the last line of stderr is compared
    with CPython. Real ASan errors stay; they change the exit code and are reported.
    """
    kept = []
    for line in text.splitlines():
        if re.match(r"==\d+==WARNING: (?:AddressSanitizer|ASan)", line):
            continue
        if line == "False positive error reports may follow":
            continue
        if line.startswith("For details see https://github.com/google/sanitizers/issues/"):
            continue
        kept.append(line)
    return "\n".join(kept)


def compute_fingerprint() -> str:
    """全テストに共通の指紋: ビルドの設定、g++ と CPython の版、OS。1 回の実行につき 1 回だけ計算する。

    ランタイムは含めない。PCH 版の C++ は #include だけなので、そのテストが使うランタイムのファイルの中身を、テストごとのキーに入れる
    （cache_key）。ランタイムの、ほかのファイルを変えても、そのテストの結果は、再利用できる。
    """
    return base_fingerprint(
        f"format {CACHE_FORMAT} harness {HARNESS}",
        " ".join(CXX),
        f"sanitize {SANITIZE}",
        f"timeout {RUN_TIMEOUT}",
    )


def code_lines(text: str) -> str:
    return "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))


def cache_key(path: Path, cpp: str, opt: str, stdin_path: Path) -> str | None:
    """このテストの結果のキー。キャッシュしてはいけないテストは None。"""
    if CACHE is None:
        return None
    src = path.read_text(encoding="utf-8")
    if NOCACHE_RE.search(code_lines(src)) or "# competitive_transpiler: no-cache" in src:
        return None
    m = INCLUDE_RE.search(cpp)
    runtime = runtime_text(select(cpp)) if m is not None else ""  # 使うファイルだけ（埋め込み版は、cpp に入っている）
    return CACHE.key(opt, cpp, src, stdin_path.read_text(encoding="utf-8") if stdin_path.exists() else "\0absent",
                     runtime)


def cache_get(key: str) -> bool:
    return CACHE is not None and CACHE.get(key) == "PASS\n"  # 保存するのは PASS だけ


def cache_put(key: str) -> None:
    if CACHE is not None:
        CACHE.put(key, "PASS\n")


def is_pending(path: Path) -> bool:
    return rel_name(path).startswith("pending/")


EXPECTED_FAILURE_RE = re.compile(r"^#\s*期待する失敗:\s*(\S+)", re.M)
FAILURE_KINDS = ("変換エラー", "ビルド失敗", "内部エラー", "出力の差", "時間切れ")


OPTION_RE = re.compile(r"^#\s*変換のオプション:\s*--int-overflow=(check|wrap|promote)", re.M)


def int_overflow_of(path: Path) -> str:
    """テストの先頭のコメント（最初の 10 行）に `# 変換のオプション: --int-overflow=promote` があれば、そのテストだけ、その値で変換する。"""
    head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:10])
    m = OPTION_RE.search(head)
    return m.group(1) if m else INT_OVERFLOW


def expected_failure(path: Path) -> str | None:
    """pending/ のテストの先頭のコメント（最初の 10 行）に書かれた、期待する失敗の種類。"""
    head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:10])
    m = EXPECTED_FAILURE_RE.search(head)
    return m.group(1) if m else None


class Job:
    """1 件のテストの、段階ごとの状態。段階は 変換 → コンパイル → リンク → 実行（C++ と CPython の実行と、比較）。"""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.name = rel_name(path).replace("/", "__")  # 別のフォルダの同名ファイルと衝突しないようにする
        self.perf = rel_name(path).startswith("perf/")
        # Performance tests measure runtime, so AddressSanitizer would change the result.
        self.sanitize = "none" if self.perf else SANITIZE
        # 性能を測る perf/ だけ最適化する。それ以外はビルド時間を優先して最適化しない。
        self.opt = "-O2" if self.perf else "-O0"
        # perf/ と --embed のときは、提出物と同じ「ランタイムを埋め込んだ単一ファイル」でビルドする。
        # それ以外は、ランタイムをプリコンパイル済みヘッダーで読み込み、ビルドを速くする。
        self.int_overflow = int_overflow_of(path)  # --int-overflow（テストの先頭のコメントで、テストごとに指定できる）
        self.use_pch = not EMBED_ALL and not self.perf and self.int_overflow != "promote" and self.sanitize == "none"
        self.stdin_path = path.with_suffix(".in")
        self.cpp = ""
        self.key: str | None = None
        self.include: list[str] = []
        self.times: dict[str, float] = {}
        self.result: tuple[bool, str, str] | None = None  # 終わったとき: (合否, 失敗の説明, 失敗の種類)
        self.final: tuple[bool, str] | None = None  # pending/ の扱いを反映した、最終の (合否, 説明)

    @property
    def obj(self) -> Path:
        return self.tmp / f"{self.name}.o"

    tmp: Path


def settle(job: Job) -> tuple[bool, str]:
    """job.result に、pending/ の扱い（期待どおりの失敗は成功）を反映して、最終の (合否, 説明) にする。"""
    assert job.result is not None
    ok, msg, kind = job.result
    path = job.path
    if is_pending(path):
        if ok:  # 失敗を期待していたのに通った
            return False, "通るようになりました。pending/ から出して、features/ の同じ領域へ移してください"
        want = expected_failure(path)
        if want is not None and want not in FAILURE_KINDS:
            return False, f"「期待する失敗」の種類が不明です: {want}（{'、'.join(FAILURE_KINDS)} のどれか）"
        if want is not None and want != kind:
            return False, f"期待した失敗は {want} ですが、実際は {kind} でした:\n{msg}"
        with CACHE_LOCK:
            PENDING_FAILED.add(rel_name(path))
        return True, ""  # 期待どおり失敗した
    return ok, msg


def guarded(stage, job: Job) -> None:
    """段階の関数を実行する。例外は、そのテストの失敗にする。終わった（失敗か、キャッシュ済みの成功）なら job.result を設定する。"""
    try:
        stage(job)
    except subprocess.TimeoutExpired as e:
        job.result = (False, f"時間切れ: {e.cmd[0] if e.cmd else ''}", "時間切れ")
    except Exception:  # テストランナー自身の不具合も、1 件の失敗として報告する
        import traceback
        job.result = (False, "ランナーの例外:\n" + traceback.format_exc(), "ランナーの例外")


def build_errors(stderr: str) -> str:
    errs = [ln for ln in stderr.splitlines() if "error" in ln or "undefined reference" in ln][:6]
    return "g++ に失敗:\n  " + "\n  ".join(errs)


def stage_convert(job: Job) -> None:
    t0 = time.perf_counter()
    try:
        job.cpp = compile_file(job.path, Diagnostics(), embed_runtime=not job.use_pch, int_overflow=job.int_overflow, bounds_check=BOUNDS_CHECK)
    except CompileError as e:
        job.result = (False, "変換に失敗: " + e.format(job.path.name), "変換エラー")
        return
    except Exception:  # コンパイラ自身の不具合
        import traceback
        job.result = (False, "コンパイラの内部エラー:\n" + traceback.format_exc(), "内部エラー")
        return
    job.times["変換"] = time.perf_counter() - t0
    job.key = cache_key(job.path, job.cpp, job.opt, job.stdin_path)
    if job.key is not None and cache_get(job.key):
        with CACHE_LOCK:
            CACHE_HITS.add(rel_name(job.path))
        job.result = (True, "", "")


def stage_compile(job: Job) -> None:
    t0 = time.perf_counter()
    pch = PCH_POOL.get(job.cpp, job.opt) if job.use_pch and PCH_POOL is not None else None
    job.times["PCH 待ち"] = time.perf_counter() - t0  # PCH を作る（または、別のスレッドが作るのを待つ）時間
    t0 = time.perf_counter()
    if job.use_pch and pch is None:  # PCH を作れなかったので、埋め込み版でビルドする
        job.cpp = compile_file(job.path, Diagnostics(), embed_runtime=True, int_overflow=job.int_overflow, bounds_check=BOUNDS_CHECK)
    cpp_path = job.tmp / f"{job.name}.cpp"
    cpp_path.write_text(job.cpp, encoding="utf-8")
    include = ["-I", str(pch)] if pch is not None else []
    r = subprocess.run(CXX + sanitize_flags(job.sanitize) + [job.opt] + include + ["-c", str(cpp_path), "-o", str(job.obj)],
                       capture_output=True, text=True)
    job.times["g++"] = time.perf_counter() - t0
    if r.returncode != 0:
        job.result = (False, build_errors(r.stderr), "ビルド失敗")


def stage_link(job: Job) -> None:
    t0 = time.perf_counter()
    r = subprocess.run(CXX + sanitize_flags(job.sanitize) + [job.opt, str(job.obj), "-o", str(job.tmp / job.name)], capture_output=True, text=True)
    job.times["リンク"] = time.perf_counter() - t0
    if r.returncode != 0:
        job.result = (False, build_errors(r.stderr), "ビルド失敗")


def stage_run(job: Job) -> None:
    exe = job.tmp / job.name
    t1 = time.perf_counter()
    stdin_data = job.stdin_path.read_text(encoding="utf-8") if job.stdin_path.exists() else ""
    mine = subprocess.run([str(exe)], input=stdin_data, capture_output=True, text=True, timeout=RUN_TIMEOUT)
    t2 = time.perf_counter()
    ref = subprocess.run([sys.executable, str(job.path)], input=stdin_data, capture_output=True, text=True,
                         timeout=RUN_TIMEOUT)
    t3 = time.perf_counter()
    job.times["C++ の実行"] = t2 - t1
    job.times["CPython の実行"] = t3 - t2
    with TIMES_LOCK:
        TIMES[rel_name(job.path)] = {"変換": job.times["変換"], "PCH 待ち": job.times.get("PCH 待ち", 0.0),
                                     "g++": job.times["g++"], "リンク": job.times["リンク"], "C++ の実行": job.times["C++ の実行"],
                                     "CPython の実行": job.times["CPython の実行"]}

    problems = []
    if mine.stdout != ref.stdout:
        problems.append("標準出力が異なります")
        a, b = mine.stdout.splitlines(), ref.stdout.splitlines()
        for i in range(max(len(a), len(b))):
            x = a[i] if i < len(a) else "<なし>"
            y = b[i] if i < len(b) else "<なし>"
            if x != y:
                problems.append(f"  {i + 1} 行目\n    competitive_transpiler : {x}\n    CPython: {y}")
                break
    if mine.returncode != ref.returncode:
        problems.append(f"終了コードが異なります: competitive_transpiler={mine.returncode} CPython={ref.returncode}")
    stderr = mine.stderr
    if job.sanitize == "address":
        stderr = without_sanitizer_warnings(stderr)
    if ref.returncode != 0 and last_line(stderr) != last_line(ref.stderr):
        problems.append(
            f"エラーの最終行が異なります\n    competitive_transpiler : {last_line(stderr)}\n    CPython: {last_line(ref.stderr)}")
    if not problems and job.key is not None:
        cache_put(job.key)  # 保存するのは PASS だけ
    job.result = (not problems, "\n".join(problems), "" if not problems else "出力の差")


STAGES = (("変換", stage_convert), ("コンパイル", stage_compile), ("リンク", stage_link), ("実行", stage_run))


def run_all(jobs: list[Job], workers: int) -> None:
    """全件を、段階ごとに（全件変換 → 全件コンパイル → 全件リンク → 全件実行の順に）進める。

    失敗は、その場で表示する。終わったテスト（失敗、キャッシュ済み）は、次の段階へ進まない。
    perf/ は、実行時間を測るので、並列にせず、最後に 1 件ずつ、全段階を続けて行う。
    """
    parallel = [j for j in jobs if not j.perf]
    serial = [j for j in jobs if j.perf]

    def finish(job: Job, progress: Progress | None) -> None:
        job.final = settle(job)
        if not job.final[0]:
            if FAIL_FAST:
                STOP.set()
            text = f"FAIL {rel_name(job.path)}\n" + "\n".join("    " + ln for ln in job.final[1].splitlines()[:8])
            if progress is not None:
                progress.report(text)
            else:
                print(text, file=sys.stderr, flush=True)

    alive = parallel
    for label, stage in STAGES:
        if not alive:
            break
        progress = Progress(len(alive), label)

        def work(job: Job, stage=stage, progress=progress) -> Job:
            if STOP.is_set():
                return job  # 最初の失敗で止める: まだ始めていないテストは、実行しない
            guarded(stage, job)
            if job.result is not None:
                finish(job, progress)
            progress.tick(bad=job.result is not None and job.final is not None and not job.final[0])
            return job

        with ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(work, alive))
        alive = [j for j in alive if j.result is None]
        if STOP.is_set():
            return
    for job in alive:  # 全段階を通った（result が設定されなかった）ものは、ない（stage_run が必ず設定する）
        raise AssertionError(job.path)
    for job in serial:
        if STOP.is_set():
            return
        for _, stage in STAGES:
            guarded(stage, job)
            if job.result is not None:
                break
        finish(job, None)


def run_ref(path: Path) -> subprocess.CompletedProcess:
    stdin_path = path.with_suffix(".in")
    stdin_data = stdin_path.read_text(encoding="utf-8") if stdin_path.exists() else ""
    return subprocess.run([sys.executable, str(path)], input=stdin_data, capture_output=True, text=True,
                          timeout=RUN_TIMEOUT)


def ref_only(files: list[Path], verbose: bool) -> int:
    """テストを CPython だけで 2 回実行し、出力が毎回同じか、終了コードが何かを調べる。"""
    unstable, nonzero = [], []
    for f in files:
        a, b = run_ref(f), run_ref(f)
        if (a.stdout, a.returncode, last_line(a.stderr)) != (b.stdout, b.returncode, last_line(b.stderr)):
            unstable.append(rel_name(f))
        if a.returncode != 0:
            nonzero.append((rel_name(f), last_line(a.stderr)))
        if verbose:
            print(f"--- {rel_name(f)}（終了コード {a.returncode}）")
            print(a.stdout, end="" if a.stdout.endswith("\n") or not a.stdout else "\n")
            if a.returncode != 0:
                print("stderr:", last_line(a.stderr))
    print(f"CPython だけで {len(files)} 件を実行しました")
    if unstable:
        print("\n出力が毎回は同じにならないテスト（テストとして不適切です。時刻、乱数、アドレスなどを使っていないか確認してください）:")
        for n in unstable:
            print("  ", n)
    if nonzero:
        print("\n終了コードが 0 以外のテスト（実行時エラーを確かめるテストなら、意図どおりです）:")
        for n, msg in nonzero:
            print(f"   {n}: {msg}")
    return 1 if unstable else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", help="テスト名に含まれる文字列（省略すると全件）")
    ap.add_argument("-j", type=int, default=6)
    ap.add_argument("--keep-going", action="store_true", help="失敗しても止めず、全件を実行する（既定は、最初の失敗で止める）")
    ap.add_argument("-v", action="store_true", help="成功したテストも表示する")
    ap.add_argument("--embed", action="store_true", help="すべてのテストを、ランタイムを埋め込んだ単一ファイルでビルドする（遅い）")
    ap.add_argument("--ref-only", action="store_true", help="CPython だけで実行する（変換器は使わない）")
    ap.add_argument("--no-cache", action="store_true", help="結果キャッシュを使わず、すべてビルドして実行する")
    ap.add_argument("--int-overflow", choices=("check", "wrap", "promote"), default="check",
                    help="変換器の --int-overflow（wrap のとき、桁あふれするテストは CPython と一致しない）")
    ap.add_argument("--bounds-check", choices=("check", "off"), default="check",
                    help="変換器の --bounds-check（off のとき、IndexError を期待するテストは CPython と一致しない）")
    ap.add_argument("--no-pending", action="store_true",
                    help="pending/ のテストを除く（pending/ は、check での期待する失敗を持つので、promote などでは、除く）")
    ap.add_argument("--timing", action="store_true", help="段階（変換、g++、実行）ごとの所要時間を表示する")
    ap.add_argument("--sanitize", choices=("none", "address", "undefined"), default="address",
                    help="g++ のサニタイザー（既定は address。none で無効。perf/ は常に none）")
    args = ap.parse_args()

    files = sorted(FEATURES.rglob("*.py"))
    if args.names:
        files = [f for f in files if any(n in rel_name(f) for n in args.names)]
    if args.no_pending:
        files = [f for f in files if not is_pending(f)]
    if not files:
        print("テストが見つかりません")
        return 1

    if args.ref_only:
        return ref_only(files, args.v)
    global CACHE, EMBED_ALL, INT_OVERFLOW, BOUNDS_CHECK, PCH_POOL, FAIL_FAST, SANITIZE, RUN_TIMEOUT
    EMBED_ALL = args.embed
    FAIL_FAST = not args.keep_going
    INT_OVERFLOW = args.int_overflow
    BOUNDS_CHECK = args.bounds_check
    SANITIZE = args.sanitize
    if SANITIZE != "none":
        RUN_TIMEOUT = max(RUN_TIMEOUT, 60)
    if SANITIZE == "address":
        os.environ["ASAN_OPTIONS"] = "detect_leaks=0"
    if not args.no_cache:
        CACHE = ResultCache(CACHE_DIR, compute_fingerprint())
        CACHE.prune()
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        PCH_POOL = PchPool(tmp, CXX)
        wall0 = time.perf_counter()
        # perf/ は、実行時間を測るテストなので、ほかのテストと並列にしない（CPython 側が、負荷で時間切れになるため）。
        # 並列のテストを先に終えてから、perf/ を 1 件ずつ実行する。
        jobs = [Job(f) for f in files]
        for jb in jobs:
            jb.tmp = tmp
        run_all(jobs, args.j)
        results = [jb.final for jb in jobs]
        wall = time.perf_counter() - wall0

    if args.timing and TIMES:
        phases = list(next(iter(TIMES.values())))
        print(f"全体の実時間（real）: {wall:.1f} 秒（-j {args.j}）。次はテスト {len(TIMES)} 件の、段階ごとの合計（並列分を足した値）")
        total = sum(sum(t.values()) for t in TIMES.values())
        for p in phases:
            s = sum(t[p] for t in TIMES.values())
            print(f"  {p:14s} {s:8.1f} 秒  {100 * s / total:5.1f}%  （1 件あたり平均 {s / len(TIMES):.2f} 秒）")
        if PCH_POOL is not None:
            print(f"  PCH: {PCH_POOL.builds} 組を作成（作成にかかった時間の合計 {PCH_POOL.build_seconds:.1f} 秒）")
        print("  g++ が遅い順:")
        for n, t in sorted(TIMES.items(), key=lambda kv: -kv[1]["g++"])[:5]:
            print(f"    {t['g++']:.2f} 秒 {n}")
        print("  実行が遅い順（C++ / CPython の合計）:")
        for n, t in sorted(TIMES.items(), key=lambda kv: -(kv[1]["C++ の実行"] + kv[1]["CPython の実行"]))[:5]:
            print(f"    {t['C++ の実行']:.2f} / {t['CPython の実行']:.2f} 秒 {n}")
        print()

    failed = 0
    skipped = 0
    for f, r in zip(files, results):
        if r is None:  # 最初の失敗で止めたため、実行していない
            skipped += 1
            continue
        ok, msg = r
        if ok:
            if args.v:
                print(f"PASS {rel_name(f)}")
        else:
            failed += 1
            print(f"FAIL {rel_name(f)}")
            for ln in msg.splitlines():
                print("   ", ln)
    notes = []
    if CACHE_HITS:
        notes.append(f"{len(CACHE_HITS)} 件はキャッシュから再利用")
    if PENDING_FAILED:
        notes.append(f"{len(PENDING_FAILED)} 件は pending/ で、期待どおり失敗")
    note = f"（うち {'、'.join(notes)}）" if notes else ""
    if skipped:
        print(f"\n最初の失敗で止めました（{skipped} 件は、実行していません。全件の失敗を見るには --keep-going）")
        print(f"{len(files) - failed - skipped}/{len(files)} 件が成功、{failed} 件が失敗{note}")
        return 1
    print(f"\n{len(files) - failed}/{len(files)} 件が成功{note}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
