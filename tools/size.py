"""Measure regular and compact C++ sizes without building or running solutions.

    uv run python tools/size.py aplusb lca --baseline-root ../baseline

Both transpilers read the current checkout's solutions. Omit names for all.

For CI sharding, --shard-index/--shard-count select a subset of the sorted
problem names, and --merge-results combines the JSON files from all shards.
"""

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOLUTIONS = ROOT / "tests/librarychecker/solutions"
MODES = ("int64", "bigint")
VARIANTS = {
    mode + ("_compact" if compact else ""): (mode, compact)
    for mode in MODES
    for compact in (False, True)
}
LIMIT = 64 * 1024


def measure(
    root: Path,
    source: Path,
    variant: str,
    passes: bool = False,
    *,
    legacy: bool = False,
) -> dict:
    mode, compact = VARIANTS[variant]
    # Use a fresh interpreter in the selected checkout, not an installed package.
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "output.cpp"
        command = [
            sys.executable,
            "-E",
            "-S",
            "-m",
            "competitive_transpiler",
            str(source),
            "-o",
            str(output),
        ]
        if legacy:
            old_mode = "promote" if mode == "bigint" else "wrap"
            command.extend([f"--int-overflow={old_mode}", "--bounds-check=off"])
        elif mode == "bigint":
            command.append("--bigint")
        if compact:
            command.append("--compact")
        start = time.perf_counter()
        try:
            proc = subprocess.run(
                command, cwd=root, capture_output=True, timeout=120
            )
        except subprocess.TimeoutExpired:
            return {"error": "Transpiler timed out after 120000 ms"}
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        if proc.returncode or not output.exists() or not output.stat().st_size:
            detail = proc.stderr.decode(errors="replace").strip()[-2000:]
            return {
                "error": f"Exit {proc.returncode}, no valid output: {detail}",
                "cli_ms": elapsed,
            }
        record = {"bytes": output.stat().st_size, "cli_ms": elapsed}
        if compact and passes:
            command = [
                sys.executable,
                "-E",
                "-S",
                str(ROOT / "tools/compact_passes.py"),
                str(source),
                mode,
                str(output),
            ]
            proc = subprocess.run(
                command, cwd=root, capture_output=True, timeout=120
            )
            if proc.returncode:
                return {
                    "error": proc.stderr.decode(errors="replace")[-2000:],
                    "cli_ms": elapsed,
                }
            record["passes"] = json.loads(proc.stdout)
        return record


def summarize(results: list[dict]) -> dict:
    sizes = sorted(r["bytes"] for r in results if "bytes" in r)
    fits = sum(size <= LIMIT for size in sizes)
    return {
        "total": len(results),
        "fits": fits,
        "over": len(sizes) - fits,
        "failed": len(results) - len(sizes),
        "median": statistics.median(sizes) if sizes else None,
        "p90": sizes[math.ceil(len(sizes) * 0.9) - 1] if sizes else None,
        "max": max(sizes, default=None),
        "excess": sum(max(0, size - LIMIT) for size in sizes),
    }


def add_summaries(data: dict) -> None:
    results = data["results"]
    labels = list(data["revisions"])
    summaries = {}
    for variant, rows in results.items():
        for row in rows.values():
            if "baseline" in row and all(
                "bytes" in row[label] for label in labels
            ):
                row["delta"] = (
                    row["current"]["bytes"] - row["baseline"]["bytes"]
                )
        summaries[variant] = {
            label: summarize([row[label] for row in rows.values()])
            for label in labels
        }
    for mode in MODES:
        compact = mode + "_compact"
        for label in labels:
            summaries[compact][label]["newly_fit"] = sum(
                results[compact][name][label]["bytes"]
                <= LIMIT
                < results[mode][name][label]["bytes"]
                for name in results[mode]
                if "bytes" in results[mode][name][label]
                and "bytes" in results[compact][name][label]
            )
    data["summary"] = summaries


def report(data: dict) -> str:
    lines = [
        "# Size (bytes)",
        "",
        "64 KiB = 65,536 bytes. Bounds checks off. No compilation or correctness checks.",
        "",
    ]
    labels = sorted(data["revisions"], key=lambda label: label != "current")
    for label in labels:
        revision = data["revisions"][label]
        lines.append(f"- {label}: `{revision}`")
    lines += [
        "",
        "| Mode | Compact | Revision | Within limit | Over | Failed | Median | P90 | Max | Total excess |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for variant, (mode, compact) in VARIANTS.items():
        for label in labels:
            s = data["summary"][variant][label]
            stats = " | ".join(
                str(s[k]) if s[k] is not None else "—"
                for k in ("over", "failed", "median", "p90", "max", "excess")
            )
            total = s["total"]
            within = (
                f"{s['fits']}/{total} ({s['fits'] / total:.1%})"
                if total
                else "0/0"
            )
            lines.append(
                f"| {mode} | {'yes' if compact else 'no'} | {label} | "
                f"{within} | {stats} |"
            )
    lines += [
        "",
        "| Mode | Revision | Fit without compact | Newly fit with compact |",
        "|---|---|---:|---:|",
    ]
    for mode in MODES:
        for label in labels:
            regular = data["summary"][mode][label]["fits"]
            gained = data["summary"][mode + "_compact"][label]["newly_fit"]
            lines.append(f"| {mode} | {label} | {regular} | {gained} |")
    results = data["results"]
    lines += [
        "",
        "<details><summary>Per solution (current bytes)</summary>",
        "",
        "| Problem | int64 | int64 compact | bigint | bigint compact |",
        "|---|---:|---:|---:|---:|",
    ]
    for name in data["sources_sha256"]:
        sizes = [
            str(results[v][name]["current"].get("bytes", "FAIL"))
            for v in VARIANTS
        ]
        lines.append(f"| `{name}` | " + " | ".join(sizes) + " |")
    lines += ["", "</details>", ""]
    for variant in VARIANTS:
        rows = results[variant]
        passes = [
            row["current"]["passes"]
            for row in rows.values()
            if "passes" in row["current"]
        ]
        if not passes and "baseline" not in labels:
            continue
        lines += ["", f"## {variant.replace('_', ' ')}", ""]
        if passes:
            mined = sum(p["macro_mining"] for p in passes)
            lines += [f"Macro mining ran on {mined}/{len(passes)} outputs.", ""]
            lines += [
                "| Stage | Median bytes | Median saved vs previous |",
                "|---|---:|---:|",
            ]
            previous = None
            for key in (
                "full",
                "pruned",
                "whitespace",
                "renamed",
                "macros",
                "final",
            ):
                saved = (
                    statistics.median(p[previous] - p[key] for p in passes)
                    if previous
                    else "—"
                )
                lines.append(
                    f"| {key} | {statistics.median(p[key] for p in passes)} | {saved} |"
                )
                previous = key
            lines.append("")
        if "baseline" in labels:
            lines.extend(baseline_report(rows))
    return "\n".join(lines)


def baseline_report(rows: dict) -> list[str]:
    lines = []
    paired = [row for row in rows.values() if "delta" in row]
    entered = sum(
        row["current"]["bytes"] <= LIMIT < row["baseline"]["bytes"]
        for row in paired
    )
    left = sum(
        row["baseline"]["bytes"] <= LIMIT < row["current"]["bytes"]
        for row in paired
    )
    lines += [
        f"Paired: {len(paired)}/{len(rows)}. Newly within limit: {entered}. "
        f"Newly over limit: {left}. Δ = current − baseline.",
        "",
    ]
    changes = sorted(
        (row["delta"], name) for name, row in rows.items() if "delta" in row
    )
    for title, sign, entries in [
        ("Largest reductions", -1, changes),
        ("Largest increases", 1, changes[::-1]),
    ]:
        examples = [
            f"`{name}` ({delta:+})"
            for delta, name in entries[:5]
            if sign * delta > 0
        ]
        if examples:
            lines += [f"{title}: {', '.join(examples)}", ""]
    lines += [
        "<details><summary>Per solution (bytes)</summary>",
        "",
        "| Problem | Current | Baseline | Δ | Current excess |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, row in rows.items():
        size = row["current"].get("bytes")
        excess = max(0, size - LIMIT) if size is not None else "—"
        baseline = (
            row["baseline"].get("bytes", "FAIL") if "baseline" in row else "—"
        )
        delta = f"{row['delta']:+}" if "delta" in row else "—"
        lines.append(
            f"| `{name}` | {size or 'FAIL'} | {baseline} | {delta} | {excess} |"
        )
    lines += ["", "</details>", ""]
    return lines


def merge_results(paths: list[Path]) -> dict:
    if not paths:
        raise ValueError("No shard result files")
    shards = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    first = shards[0]
    for key in ("limit_bytes", "variants", "bounds_check", "revisions"):
        if any(shard.get(key) != first.get(key) for shard in shards):
            raise ValueError(f"Shard results disagree on {key}")
    sources: dict[str, str] = {}
    results = {variant: {} for variant in first["results"]}
    for shard in shards:
        for name, sha in shard["sources_sha256"].items():
            if name in sources and sources[name] != sha:
                raise ValueError(f"Shard results disagree on {name}")
            sources[name] = sha
        for variant, rows in shard["results"].items():
            if variant not in results:
                raise ValueError(f"Unknown variant in shard: {variant}")
            for name, row in rows.items():
                if name in results[variant]:
                    raise ValueError(f"Duplicate result: {variant} {name}")
                results[variant][name] = row
    data = {
        "limit_bytes": first["limit_bytes"],
        "variants": first["variants"],
        "bounds_check": first["bounds_check"],
        "python": first.get("python"),
        "platform": first.get("platform"),
        "jobs": sum(int(shard.get("jobs", 0)) for shard in shards),
        "shards": len(shards),
        "revisions": first["revisions"],
        "sources_sha256": {name: sources[name] for name in sorted(sources)},
        "results": {
            variant: {
                name: results[variant][name]
                for name in sorted(results[variant])
            }
            for variant in results
        },
    }
    add_summaries(data)
    return data


def macro_mining_failed(results: dict) -> bool:
    failed = False
    for mode in MODES:
        rows = results[mode + "_compact"]
        if not any(
            r["current"].get("passes", {}).get("macro_mining")
            for r in rows.values()
        ):
            print(
                f"{mode}: macro mining skipped for every output",
                file=sys.stderr,
            )
            failed = True
    return failed


def write_results(data: dict, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (output / "summary.md").write_text(report(data), encoding="utf-8")
    print(json.dumps(data["summary"], indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problems", nargs="*")
    parser.add_argument(
        "--baseline-root", type=Path, help="Separate Git checkout to compare"
    )
    parser.add_argument(
        "--passes",
        action="store_true",
        help="Also measure intermediate compact outputs for the current revision",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "build/size")
    parser.add_argument(
        "-j", "--jobs", type=int, default=min(os.cpu_count() or 1, 8)
    )
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument(
        "--merge-results",
        nargs="+",
        type=Path,
        help="Merge results JSON files from sharded runs",
    )
    args = parser.parse_args()
    available = {p.stem: p for p in SOLUTIONS.glob("*.py")}
    if args.merge_results:
        if (
            args.problems
            or args.baseline_root
            or args.passes
            or args.shard_index != 0
            or args.shard_count != 1
        ):
            parser.error(
                "--merge-results cannot be combined with measurement options"
            )
        data = merge_results(args.merge_results)
        write_results(data, args.output)
        failed = any(s["current"]["failed"] for s in data["summary"].values())
        has_passes = any(
            "passes" in row["current"]
            for variant in data["results"].values()
            for row in variant.values()
        )
        if has_passes and len(data["sources_sha256"]) == len(available):
            failed = macro_mining_failed(data["results"]) or failed
        return int(failed)
    names = sorted(set(args.problems) or available.keys())
    if not names or args.jobs < 1:
        parser.error("Need at least one solution and one worker")
    if unknown := set(names) - available.keys():
        parser.error(f"Unknown problems: {', '.join(sorted(unknown))}")
    if args.shard_count < 1 or not 0 <= args.shard_index < args.shard_count:
        parser.error("Invalid shard index or shard count")
    names = names[args.shard_index :: args.shard_count]
    roots = {"current": ROOT}
    if args.baseline_root:
        roots["baseline"] = args.baseline_root.resolve()
    for root in roots.values():
        if not (root / "competitive_transpiler/__main__.py").is_file():
            parser.error(f"No transpiler under {root}")
    # Old baseline checkouts use the value-based CLI. Probe once per run.
    legacy_baseline = (
        "baseline" in roots
        and "--int-overflow"
        in subprocess.check_output(
            [
                sys.executable,
                "-E",
                "-S",
                "-m",
                "competitive_transpiler",
                "--help",
            ],
            cwd=roots["baseline"],
            text=True,
        )
    )
    results = {variant: {name: {} for name in names} for variant in VARIANTS}
    data = {
        "limit_bytes": LIMIT,
        "variants": {
            v: {"bigint": mode == "bigint", "compact": compact}
            for v, (mode, compact) in VARIANTS.items()
        },
        "bounds_check": False,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "jobs": args.jobs,
        "revisions": {
            label: subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True
            ).strip()
            for label, root in roots.items()
        },
        "sources_sha256": {
            n: hashlib.sha256(available[n].read_bytes()).hexdigest()
            for n in names
        },
        "results": results,
    }
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        tasks = {
            pool.submit(
                measure,
                root,
                available[name],
                variant,
                args.passes and label == "current",
                legacy=label == "baseline" and legacy_baseline,
            ): (variant, name, label)
            for name in names
            for variant in VARIANTS
            for label, root in roots.items()
        }
        for index, task in enumerate(as_completed(tasks), 1):
            variant, name, label = tasks[task]
            record = results[variant][name][label] = task.result()
            if "error" in record:
                print(variant, name, label, record["error"], file=sys.stderr)
            if index % 20 == 0 or index == len(tasks):
                print(f"{index}/{len(tasks)} conversions", flush=True)
    add_summaries(data)
    write_results(data, args.output)
    failed = any(s["current"]["failed"] for s in data["summary"].values())
    # A single source may legitimately require the safe fallback. A whole
    # suite bypassing macro mining signals a regression in the shared runtime.
    if args.passes and not args.problems and args.shard_count == 1:
        failed = macro_mining_failed(results) or failed
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
