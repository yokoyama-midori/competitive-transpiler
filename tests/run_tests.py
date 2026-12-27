"""Run differential tests for individual transpiler features.

Verify each tests/features/*.py file separately, in this order
(differential testing):
  1. Transpile it to C++ with competitive_transpiler and build
     it with g++.
  2. Run the same source under CPython.
  3. Compare stdout, the exit code, and the last line of stderr
     (the exception name and message).

- A test that needs input reads a same-named .in file on stdin.
- Tests only check that behavior matches Python. Do not rewrite
  or delete test contents for the transpiler's convenience.
- Tests that are "not supported yet" or "expected to fail even
  though they run under Python" are distinguished by path: put
  them under features/pending/. Pending tests are run expecting
  failure, and a pass is reported as a failure (so they can be
  moved to the same area under features/). The reason may be
  noted in a comment.
- A pending test may declare its expected failure kind with a
  leading "# Expected failure: <kind>" comment. When present, a
  mismatch in failure kind is reported as a failure (to catch,
  e.g., an expected transpilation error becoming a g++ failure).
  Kinds are conversion error (the transpiler raises CompileError),
  build failure (g++ cannot compile the generated C++), internal
  error (an exception in the transpiler), output mismatch (stdout,
  exit code, or the last stderr line differs from CPython), or
  timeout. Without a declaration, any failure kind counts as
  expected.

- A leading comment in the first ten lines such as
  "# Transpiler option: --bigint" transpiles only that test
  with that option (overriding the command line). Use it for
  tests that need arbitrary-precision integers, which are not
  the default (int64). "# Transpiler option: --compact" also
  selects compact output for that test.

- Tests are transpiled with --bounds-check so that index errors
  raise IndexError like CPython. Pass --no-bounds-check to turn
  the check off.

perf/ tests measure runtime, so run them one at a time after
all other tests finish (to avoid CPython timing out under
parallel load).

Usage: uv run python tests/run_tests.py [name substring ...]
       [-j jobs] [-v] [--ref-only]

  --ref-only: Run tests under CPython only (no transpiler). Use
              it right after writing a test to check that the
              output is stable and behavior is as intended.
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

from competitive_transpiler import CompileError, compile_file  # noqa: E402
from competitive_transpiler.errors import Diagnostics  # noqa: E402
from tools.progress import Progress  # noqa: E402

FEATURES = ROOT / "tests" / "features"
CXX = ["g++", "-std=c++17", "-Werror=narrowing", "-fno-diagnostics-show-caret"]
if shutil.which("mold"):
    CXX.append(
        "-fuse-ld=mold"
    )  # Mold links faster than GNU ld; otherwise default linker.

BIGINT = False  # --bigint: arbitrary-precision integer mode
BOUNDS_CHECK = True  # --bounds-check: subscript bounds check
COMPACT = False  # --compact: minimize the output C++
SANITIZE = "address"  # --sanitize: g++ sanitizer (none for perf/)

RUN_TIMEOUT = 20
PENDING_FAILED: set[str] = set()  # pending/ tests failing as expected
STATE_LOCK = threading.Lock()
# Stop at the first failure (disabled by --keep-going). When set,
# tests that have not started yet are not run.
STOP = threading.Event()
FAIL_FAST = True

# For --timing: per-test stage times (seconds), started tests only.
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
    return [
        f"-fsanitize={kind}",
        "-fno-sanitize-recover=all",
        "-fno-omit-frame-pointer",
        "-g",
    ]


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
        if line.startswith(
            "For details see https://github.com/google/sanitizers/issues/"
        ):
            continue
        kept.append(line)
    return "\n".join(kept)


def is_pending(path: Path) -> bool:
    return rel_name(path).startswith("pending/")


EXPECTED_FAILURE_RE = re.compile(
    r"^#\s*Expected failure:\s*([^\n(]+?)\s*(?:\(.*\))?\s*$",
    re.M,
)
FAILURE_KINDS = (
    "conversion error",
    "build failure",
    "internal error",
    "output mismatch",
    "timeout",
)


BIGINT_RE = re.compile(r"^#\s*Transpiler option:.*--bigint\b", re.M)
COMPACT_RE = re.compile(r"^#\s*Transpiler option:.*--compact\b", re.M)


def bigint_of(path: Path) -> bool:
    """Check whether the test header requests arbitrary-precision integers."""
    head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:10])
    return bool(BIGINT_RE.search(head))


def compact_of(path: Path) -> bool:
    """Check whether the test header requests compact output."""
    head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:10])
    return bool(COMPACT_RE.search(head))


def expected_failure(path: Path) -> str | None:
    """Read the expected failure kind from a pending test's first ten lines."""
    head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:10])
    m = EXPECTED_FAILURE_RE.search(head)
    if not m:
        return None
    return m.group(1).strip()


class Job:
    """Track a test through transpilation, compilation, linking and execution."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.name = rel_name(path).replace(
            "/", "__"
        )  # Avoid collisions with same-named files elsewhere.
        self.perf = rel_name(path).startswith("perf/")
        # Performance tests measure runtime, so AddressSanitizer would change the result.
        self.sanitize = "none" if self.perf else SANITIZE
        # Optimize only perf/, which measures performance; skip it
        # otherwise to keep build times low.
        self.opt = "-O2" if self.perf else "-O0"
        self.bigint = (
            bigint_of(path) or BIGINT
        )  # --bigint (per-test header or the overall option)
        self.compact = (
            compact_of(path) or COMPACT
        )  # --compact (per-test setting, or the overall one)
        self.stdin_path = path.with_suffix(".in")
        self.cpp = ""
        self.include: list[str] = []
        self.times: dict[str, float] = {}
        self.result: tuple[bool, str, str] | None = (
            None  # When finished: (passed, message, failure kind)
        )
        self.final: tuple[bool, str] | None = (
            None  # Final (passed, message) after pending/ handling
        )

    @property
    def obj(self) -> Path:
        return self.tmp / f"{self.name}.o"

    tmp: Path


def settle(job: Job) -> tuple[bool, str]:
    """Return the verdict and message, treating expected failures as passes."""
    assert job.result is not None
    ok, msg, kind = job.result
    path = job.path
    if is_pending(path):
        if ok:  # Passed although failure was expected
            return (
                False,
                "it now passes. Move it out of pending/ into the same area under features/",
            )
        want = expected_failure(path)
        if want is not None and want not in FAILURE_KINDS:
            return (
                False,
                f"unknown expected failure kind: {want} (use one of: {', '.join(FAILURE_KINDS)})",
            )
        if want is not None and want != kind:
            return (
                False,
                f"expected {want}, but got {kind}:\n{msg}",
            )
        with STATE_LOCK:
            PENDING_FAILED.add(rel_name(path))
        return True, ""  # Failed as expected
    return ok, msg


def guarded(stage, job: Job) -> None:
    """Run one stage and record exceptions as test failures in job.result."""
    try:
        stage(job)
    except subprocess.TimeoutExpired as e:
        job.result = (
            False,
            f"timeout: {e.cmd[0] if e.cmd else ''}",
            "timeout",
        )
    except Exception:  # Report runner bugs as one test failure
        import traceback

        job.result = (
            False,
            "runner exception:\n" + traceback.format_exc(),
            "runner exception",
        )


def build_errors(stderr: str) -> str:
    errs = [
        ln
        for ln in stderr.splitlines()
        if "error" in ln or "undefined reference" in ln
    ][:6]
    return "g++ failed:\n  " + "\n  ".join(errs)


def stage_convert(job: Job) -> None:
    t0 = time.perf_counter()
    try:
        job.cpp = compile_file(
            job.path,
            Diagnostics(),
            bigint=job.bigint,
            bounds_check=BOUNDS_CHECK,
            compact=job.compact,
        )
    except CompileError as e:
        job.result = (
            False,
            "conversion failed: " + e.format(job.path.name),
            "conversion error",
        )
        return
    except Exception:  # Bug in the transpiler itself
        import traceback

        job.result = (
            False,
            "transpiler internal error:\n" + traceback.format_exc(),
            "internal error",
        )
        return
    job.times["convert"] = time.perf_counter() - t0


def stage_compile(job: Job) -> None:
    t0 = time.perf_counter()
    cpp_path = job.tmp / f"{job.name}.cpp"
    cpp_path.write_text(job.cpp, encoding="utf-8")
    r = subprocess.run(
        CXX
        + sanitize_flags(job.sanitize)
        + [job.opt, "-c", str(cpp_path), "-o", str(job.obj)],
        capture_output=True,
        text=True,
    )
    job.times["g++"] = time.perf_counter() - t0
    if r.returncode != 0:
        job.result = (False, build_errors(r.stderr), "build failure")


def stage_link(job: Job) -> None:
    t0 = time.perf_counter()
    r = subprocess.run(
        CXX
        + sanitize_flags(job.sanitize)
        + [job.opt, str(job.obj), "-o", str(job.tmp / job.name)],
        capture_output=True,
        text=True,
    )
    job.times["link"] = time.perf_counter() - t0
    if r.returncode != 0:
        job.result = (False, build_errors(r.stderr), "build failure")


def stage_run(job: Job) -> None:
    exe = job.tmp / job.name
    t1 = time.perf_counter()
    stdin_data = (
        job.stdin_path.read_text(encoding="utf-8")
        if job.stdin_path.exists()
        else ""
    )
    mine = subprocess.run(
        [str(exe)],
        input=stdin_data,
        capture_output=True,
        text=True,
        timeout=RUN_TIMEOUT,
    )
    t2 = time.perf_counter()
    ref = subprocess.run(
        [sys.executable, str(job.path)],
        input=stdin_data,
        capture_output=True,
        text=True,
        timeout=RUN_TIMEOUT,
    )
    t3 = time.perf_counter()
    job.times["C++ run"] = t2 - t1
    job.times["CPython run"] = t3 - t2
    with TIMES_LOCK:
        TIMES[rel_name(job.path)] = {
            "convert": job.times["convert"],
            "g++": job.times["g++"],
            "link": job.times["link"],
            "C++ run": job.times["C++ run"],
            "CPython run": job.times["CPython run"],
        }

    problems = []
    if mine.stdout != ref.stdout:
        problems.append("stdout differs")
        a, b = mine.stdout.splitlines(), ref.stdout.splitlines()
        for i in range(max(len(a), len(b))):
            x = a[i] if i < len(a) else "<missing>"
            y = b[i] if i < len(b) else "<missing>"
            if x != y:
                problems.append(
                    f"  line {i + 1}\n    competitive_transpiler : {x}\n    CPython: {y}"
                )
                break
    if mine.returncode != ref.returncode:
        problems.append(
            f"exit code differs: competitive_transpiler={mine.returncode} CPython={ref.returncode}"
        )
    stderr = mine.stderr
    if job.sanitize == "address":
        stderr = without_sanitizer_warnings(stderr)
    if ref.returncode != 0 and last_line(stderr) != last_line(ref.stderr):
        problems.append(
            f"last line of stderr differs\n    competitive_transpiler : {last_line(stderr)}\n    CPython: {last_line(ref.stderr)}"
        )
    job.result = (
        not problems,
        "\n".join(problems),
        "" if not problems else "output mismatch",
    )


STAGES = (
    ("convert", stage_convert),
    ("compile", stage_compile),
    ("link", stage_link),
    ("run", stage_run),
)


def run_all(jobs: list[Job], workers: int) -> None:
    """Run the test suite one stage at a time.

    Failures are shown as they happen. Finished tests (failed or
    cached) do not advance to the next stage. perf/ tests measure
    runtime, so run them serially last, one at a time, through
    all stages in sequence.
    """
    parallel = [j for j in jobs if not j.perf]
    serial = [j for j in jobs if j.perf]

    def finish(job: Job, progress: Progress | None) -> None:
        job.final = settle(job)
        if not job.final[0]:
            if FAIL_FAST:
                STOP.set()
            text = f"FAIL {rel_name(job.path)}\n" + "\n".join(
                "    " + ln for ln in job.final[1].splitlines()[:8]
            )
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
                return job  # First failure: do not start new tests
            guarded(stage, job)
            if job.result is not None:
                finish(job, progress)
            progress.tick(
                bad=job.result is not None
                and job.final is not None
                and not job.final[0]
            )
            return job

        with ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(work, alive))
        alive = [j for j in alive if j.result is None]
        if STOP.is_set():
            return
    for job in alive:  # None remain: stage_run always sets result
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
    stdin_data = (
        stdin_path.read_text(encoding="utf-8") if stdin_path.exists() else ""
    )
    return subprocess.run(
        [sys.executable, str(path)],
        input=stdin_data,
        capture_output=True,
        text=True,
        timeout=RUN_TIMEOUT,
    )


def ref_only(files: list[Path], verbose: bool) -> int:
    """Run each test twice with CPython to check determinism and exit codes."""
    unstable, nonzero = [], []
    for f in files:
        a, b = run_ref(f), run_ref(f)
        if (a.stdout, a.returncode, last_line(a.stderr)) != (
            b.stdout,
            b.returncode,
            last_line(b.stderr),
        ):
            unstable.append(rel_name(f))
        if a.returncode != 0:
            nonzero.append((rel_name(f), last_line(a.stderr)))
        if verbose:
            print(f"--- {rel_name(f)} (exit code {a.returncode})")
            print(
                a.stdout,
                end="" if a.stdout.endswith("\n") or not a.stdout else "\n",
            )
            if a.returncode != 0:
                print("stderr:", last_line(a.stderr))
    print(f"ran {len(files)} tests under CPython only")
    if unstable:
        print(
            "\nTests whose output is not reproducible (unsuitable as tests; check for time, random numbers, addresses, and the like):"
        )
        for n in unstable:
            print("  ", n)
    if nonzero:
        print(
            "\nTests with a non-zero exit code (expected if the test checks a runtime error):"
        )
        for n, msg in nonzero:
            print(f"   {n}: {msg}")
    return 1 if unstable else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "names",
        nargs="*",
        help="substring of the test name (default: all tests)",
    )
    ap.add_argument("-j", type=int, default=6)
    ap.add_argument(
        "--keep-going",
        action="store_true",
        help="keep going after a failure (default: stop at the first failure)",
    )
    ap.add_argument("-v", action="store_true", help="show passing tests too")
    ap.add_argument(
        "--ref-only",
        action="store_true",
        help="run under CPython only (no transpiler)",
    )
    ap.add_argument(
        "--bigint",
        action="store_true",
        help="transpile all tests with --bigint (default: int64; a leading '# Transpiler option: --bigint' opts a test in)",
    )
    ap.add_argument(
        "--no-bounds-check",
        action="store_true",
        help="transpile without --bounds-check (default: check index bounds; tests expecting IndexError need the check)",
    )
    ap.add_argument(
        "--compact",
        action="store_true",
        help="transpiler --compact (minimize the output C++)",
    )
    ap.add_argument(
        "--no-pending",
        action="store_true",
        help="skip pending/ tests (they expect failure under int64, so skip them with --bigint)",
    )
    ap.add_argument(
        "--timing",
        action="store_true",
        help="show the time of each stage (convert, g++, run)",
    )
    ap.add_argument(
        "--sanitize",
        choices=("none", "address", "undefined"),
        default="address",
        help="g++ sanitizer (default: address; none disables it; perf/ always uses none)",
    )
    args = ap.parse_args()

    files = sorted(FEATURES.rglob("*.py"))
    if args.names:
        files = [f for f in files if any(n in rel_name(f) for n in args.names)]
    if args.no_pending:
        files = [f for f in files if not is_pending(f)]
    if not files:
        print("no tests found")
        return 1

    if args.ref_only:
        return ref_only(files, args.v)
    global BIGINT, BOUNDS_CHECK, COMPACT, FAIL_FAST, SANITIZE, RUN_TIMEOUT
    FAIL_FAST = not args.keep_going
    BIGINT = args.bigint
    BOUNDS_CHECK = not args.no_bounds_check
    COMPACT = args.compact
    SANITIZE = args.sanitize
    if SANITIZE != "none":
        RUN_TIMEOUT = max(RUN_TIMEOUT, 60)
    if SANITIZE == "address":
        os.environ["ASAN_OPTIONS"] = "detect_leaks=0"
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        wall0 = time.perf_counter()
        # perf/ tests measure runtime, so do not run them in parallel
        # with other tests (load could time out the CPython side).
        # Finish the parallel tests first, then run perf/ one by one.
        jobs = [Job(f) for f in files]
        for jb in jobs:
            jb.tmp = tmp
        run_all(jobs, args.j)
        results = [jb.final for jb in jobs]
        wall = time.perf_counter() - wall0

    if args.timing and TIMES:
        phases = list(next(iter(TIMES.values())))
        print(
            f"total wall time (real): {wall:.1f}s (-j {args.j}). Next, the per-stage totals over {len(TIMES)} tests (summed across parallel runs)"
        )
        total = sum(sum(t.values()) for t in TIMES.values())
        for p in phases:
            s = sum(t[p] for t in TIMES.values())
            print(
                f"  {p:14s} {s:8.1f}s  {100 * s / total:5.1f}%  (mean {s / len(TIMES):.2f}s per test)"
            )
        print("  slowest g++ first:")
        for n, t in sorted(TIMES.items(), key=lambda kv: -kv[1]["g++"])[:5]:
            print(f"    {t['g++']:.2f}s {n}")
        print("  slowest run first (C++ + CPython):")
        for n, t in sorted(
            TIMES.items(),
            key=lambda kv: -(kv[1]["C++ run"] + kv[1]["CPython run"]),
        )[:5]:
            print(f"    {t['C++ run']:.2f} / {t['CPython run']:.2f}s {n}")
        print()

    failed = 0
    skipped = 0
    for f, r in zip(files, results):
        if r is None:  # Not run: stopped at the first failure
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
    if PENDING_FAILED:
        notes.append(
            f"{len(PENDING_FAILED)} tests are in pending/ and failed as expected"
        )
    note = f" ({'; '.join(notes)})" if notes else ""
    if skipped:
        print(
            f"\nstopped at the first failure ({skipped} tests were not run; use --keep-going to see all failures)"
        )
        print(
            f"{len(files) - failed - skipped}/{len(files)} passed, {failed} failed{note}"
        )
        return 1
    print(f"\n{len(files) - failed}/{len(files)} passed{note}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
