"""Observe one conversion in an isolated interpreter, outside CLI timing."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
from competitive_transpiler import codegen, golf
from competitive_transpiler.compiler import compile_source


def measure(source: Path, mode: str, expected: Path) -> dict[str, int]:
    sizes = {"macro_mining": 0}
    runtime = codegen.runtime_text
    emit = golf._emit
    mine = golf._mine_macros

    def bundle(names, known, **options):
        sizes["runtime_full"] = len(runtime(names, known).encode())
        text = runtime(names, known, **options)
        sizes["runtime"] = len(codegen.scan(text).source.encode())
        return text

    def compact(stream):
        sizes["pruned"] = len(stream.source.encode())
        sizes["generated"] = sizes["pruned"] - sizes["runtime"] - 1
        sizes["full"] = sizes["runtime_full"] + 1 + sizes["generated"]
        sizes["whitespace"] = len(emit([], stream.tokens).encode())
        blocked = {
            w for k, w in stream.tokens if k == "ident"
        } | stream.protected

        def mine_body(body, *args):
            sizes["macro_mining"] = 1
            # Materialize a separate copy without affecting macro selection.
            renamed = (
                golf._finalize(body.copy(), {}, blocked)
                if hasattr(golf, "_finalize")
                else emit([], body)
            )
            sizes["renamed"] = len(renamed.encode())
            return mine(body, *args)

        def output(prefix, tokens):
            text = emit(prefix, tokens)
            if prefix and "macros" not in sizes:
                sizes["macros"] = len(text.encode())
            return text

        with (
            patch.object(golf, "_mine_macros", mine_body),
            patch.object(golf, "_emit", output),
        ):
            text = golf.golf_stream(stream)
        sizes["final"] = len(text.encode())
        sizes.setdefault("macros", sizes["final"])
        sizes.setdefault("renamed", sizes["macros"])
        return text

    with (
        patch.object(codegen, "runtime_text", bundle),
        patch.object(codegen, "golf_stream", compact),
    ):
        result = compile_source(
            source.read_text(encoding="utf-8"),
            str(source),
            bigint=mode == "bigint",
            compact=True,
        )
    if result.encode() != expected.read_bytes():
        raise ValueError("Instrumented output differs from the CLI")
    # The compiler adds its provenance header outside the code generator.
    sizes["header"] = len(result.encode()) - sizes["final"]
    for stage in ("full", "pruned", "whitespace", "renamed", "macros", "final"):
        sizes[stage] += sizes["header"]
    return sizes


if __name__ == "__main__":
    print(
        json.dumps(measure(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])))
    )
