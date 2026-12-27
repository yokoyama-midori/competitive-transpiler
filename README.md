# Competitive Transpiler

A Python-to-C++ transpiler for competitive programming.

Convert your Python solution to C++17 for faster execution on online judges.

[Open the browser converter](https://yokoyama-midori.github.io/competitive-transpiler/). Conversion runs entirely in your browser.

## Performance

Execution times on [Library Checker](https://judge.yosupo.jp/) using the same Python source.

| Problem | CPython | PyPy | Transpiled C++ |
| --- | ---: | ---: | ---: |
| [Unionfind](tests/librarychecker/solutions/unionfind.py) | [275 ms](https://judge.yosupo.jp/submission/423492) | [167 ms](https://judge.yosupo.jp/submission/423493) | [25 ms](https://judge.yosupo.jp/submission/424061) |
| [Shortest Path](tests/librarychecker/solutions/shortest_path.py) | [1,982 ms](https://judge.yosupo.jp/submission/423545) | [1,157 ms](https://judge.yosupo.jp/submission/423546) | [385 ms](https://judge.yosupo.jp/submission/424062) |
| [Convolution](tests/librarychecker/solutions/convolution_mod.py) | [>5,000 ms](https://judge.yosupo.jp/submission/423548) | [718 ms](https://judge.yosupo.jp/submission/423549) | [389 ms](https://judge.yosupo.jp/submission/424063) |

The C++ code was generated with [commit `6597eab`](https://github.com/yokoyama-midori/competitive-transpiler/tree/6597eab) using 64-bit wrapping arithmetic and no bounds checks.

## Compatibility

No type annotations are required.

Competitive Transpiler supports Python features such as comprehensions, generators, closures, classes, and recursion. It also supports common standard library utilities, including `collections.deque`, `collections.Counter`, and functions from `heapq` and `bisect`.

`eval`, `exec`, multithreading, and third-party packages such as NumPy are not supported.

Python solutions to over 250 [Library Checker problems](tests/librarychecker/solutions/) have been transpiled into C++ and passed the official test cases. See the [feature tests](tests/features/) for more examples of supported functionality.

## Command line

Install [uv](https://docs.astral.sh/uv/) and clone the repository.

```bash
git clone https://github.com/yokoyama-midori/competitive-transpiler.git
cd competitive-transpiler
```

Convert a Python solution to C++.

```bash
uv run competitive-transpiler solution.py -o solution.cpp
```

Compile the generated code with GCC or Clang in C++17 mode.

```bash
g++ -std=c++17 -O2 solution.cpp -o solution
```

### Options

By default, the generated C++ assumes that all integer values, including intermediate results, fit in signed 64 bits and that all indices are in bounds. Integer overflow and out-of-range indexing can cause undefined behavior.

| Flag | Default behavior | Effect when enabled |
| --- | --- | --- |
| `--bigint` | Signed 64-bit integers | Use arbitrary-precision integers. |
| `--bounds-check` | No bounds checks | Raise `IndexError` for out-of-range indices. |
| `--compact` | Readable C++ | Minify the generated C++. |

You can combine flags. For example, if your solution uses large integers and catches `IndexError`:

```bash
uv run competitive-transpiler solution.py --bigint --bounds-check -o solution.cpp
```

## License

Competitive Transpiler and its C++ runtime are licensed under [0BSD](LICENSE). You can submit, modify, and redistribute generated C++ without crediting Competitive Transpiler or including its license.
