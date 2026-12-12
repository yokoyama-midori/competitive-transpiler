# Competitive Transpiler

A Python-to-C++17 transpiler for competitive programming. It converts Python 3 source code into standalone, self-contained C++17 code with an embedded runtime header. The generated code targets GCC or Clang and uses compiler extensions such as `__int128`.

Try it in your browser at <https://yokoyama-midori.github.io/competitive-transpiler/>.

## Browser Converter

The hosted web UI at <https://yokoyama-midori.github.io/competitive-transpiler/> runs `competitive_transpiler` entirely in your browser via [Pyodide](https://pyodide.org/) (deployed from `site/` via `.github/workflows/pages.yml`).

To build the transpiler bundle and preview `site/` locally:

```bash
uv run python tools/build_site.py
uv run python -m http.server 8000 --directory site
```

Open `http://localhost:8000`. Passing `--pyodide PATH` to `tools/build_site.py` copies a local Pyodide distribution into `site/pyodide/` instead of loading it from a CDN.

## Requirements

- Python 3.12+
- uv
- GCC or Clang with C++17 support to compile the generated C++
- `clang-format` (optional, for formatting runtime headers)

## CLI Usage

```bash
uv run python -m competitive_transpiler input.py -o output.cpp
```

Or using the installed script entry point:

```bash
uv run competitive-transpiler input.py -o output.cpp
```

Omitting `-o` writes the generated C++ to standard output.

Compile the generated file with C++17:

```bash
g++ -std=c++17 -O2 output.cpp -o a.out
```

### Options

- `-o`, `--output`: Output C++ file path (defaults to stdout).
- `--int-overflow {wrap,check,promote}` (default: `wrap`):
  - `wrap`: Signed 64-bit two's-complement wrap-around.
  - `check`: Raise `OverflowError` on 64-bit integer overflow.
  - `promote`: Use arbitrary-precision integers (standard-library modules `datetime`, `decimal`, `pprint`, `re`, and `Fraction` still raise `OverflowError` for values outside signed 64-bit).
- `--bounds-check {off,check}` (default: `off`):
  - `off`: No bounds checking on indexing (negative indices still index from the end).
  - `check`: Raise `IndexError` on out-of-range indexing.
- `--include-source`: Include the original Python source as comments at the top of the generated C++ output.

## Testing

### Feature Tests

`tests/run_tests.py` transpiles each file under `tests/features/`, compiles it with `g++ -std=c++17`, runs both the C++ binary and CPython, and compares stdout, exit code, and the last line of stderr:

```bash
uv run python tests/run_tests.py [name ...] [-j N] [-v] [--ref-only]
```

Run `uv run python tests/run_tests.py --help` for all options, including `--keep-going`, `--embed`, `--int-overflow`, `--bounds-check`, `--no-pending`, `--timing`, and `--sanitize` (AddressSanitizer by default; `--sanitize=none` disables it).

- Tests under `tests/features/pending/` are expected to fail. A pending test that starts passing is reported as a failure so that it can be moved into `tests/features/`.
- Pending tests are written for `--int-overflow=check`. Use `--no-pending` when running another mode; the CI workflow passes it automatically.
- `--ref-only` runs only CPython without invoking the transpiler.

### GitHub Actions

Feature tests and [Library Checker](https://judge.yosupo.jp/) verification (including optional PyPy timing comparison via `compare_pypy`) are configured as manual `workflow_dispatch` workflows in `.github/workflows/features.yml` and `.github/workflows/librarychecker.yml`.

### Library Checker

#### Preparation

Install `competitive-verifier` in the virtual environment used by `tests/librarychecker/run_verify.py`:

```bash
mkdir -p .cache/lc
uv venv .cache/lc/venv
uv pip install --python .cache/lc/venv/bin/python "competitive-verifier==4.2.3"
```

Then run the solutions from the repository root:

```bash
uv run python tests/librarychecker/run_verify.py [problem ...]
```

`run_verify.py` writes `build/lc/verify_files.json`, `build/lc/result.json`, per-run logs under `build/lc/verbose/`, and a summary to `build/lc/summary.json`. The CI workflow pins the `competitive-verifier` version; keep the command above in sync with `.github/workflows/librarychecker.yml`.

The verification job fails on a WA, RE, or MLE verdict. A TLE is reported in the summary but does not fail the job.

## Repository Layout

- `competitive_transpiler/`: Transpiler front-end, passes, type inference, C++ code generator, and `runtime/` C++17 headers.
- `site/`: Static web UI powered by Pyodide.
- `tests/features/`: Differential test suite against CPython.
- `tests/librarychecker/`: Library Checker solutions and verification scripts.
- `tools/`: Site bundler (`build_site.py`) and shared test-runner helpers.
- `build/`, `.cache/`: Generated files and caches (not tracked).

## License

Competitive Transpiler and its C++ runtime are available under the
[Zero-Clause BSD License (0BSD)](LICENSE). You can submit, modify, and
redistribute generated C++ without including a license notice or crediting
Competitive Transpiler. This does not change the license of your input code.

Third-party components of the browser interface retain their own licenses:
[Primer](site/primer/LICENSE), [Lucide](site/lucide-license.txt),
[Octicons](site/octicons-license.txt), and the
[editor dependencies](https://yokoyama-midori.github.io/competitive-transpiler/vendor/third-party-licenses.txt).
The hosted converter loads [Pyodide](https://github.com/pyodide/pyodide/blob/0.27.7/LICENSE) from a CDN.
