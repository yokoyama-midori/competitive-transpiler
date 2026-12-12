"""Measure compact C++ source sizes without building or running the solutions.

    uv run python tools/compact_size.py aplusb lca --baseline-root ../baseline

Both transpilers read the current checkout's solutions. Omit names for all.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
SOLUTIONS = ROOT / 'tests/librarychecker/solutions'
MODES = ('wrap', 'promote')
LIMIT = 64 * 1024


def measure(root: Path, source: Path, mode: str, passes: bool = False) -> dict:
    # Use a fresh interpreter in the selected checkout, not an installed package.
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / 'output.cpp'
        command = [sys.executable, '-E', '-S', '-m', 'competitive_transpiler',
                   str(source), '--compact', '--int-overflow', mode,
                   '--bounds-check', 'off', '-o', str(output)]
        start = time.perf_counter()
        try:
            proc = subprocess.run(command, cwd=root, capture_output=True, timeout=120)
        except subprocess.TimeoutExpired:
            return {'error': 'Transpiler timed out after 120000 ms'}
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        if proc.returncode or not output.exists() or not output.stat().st_size:
            detail = proc.stderr.decode(errors='replace').strip()[-2000:]
            return {'error': f'Exit {proc.returncode}, no valid output: {detail}', 'cli_ms': elapsed}
        record = {'bytes': output.stat().st_size, 'cli_ms': elapsed}
        if passes:
            command = [sys.executable, '-E', '-S', str(ROOT / 'tools/compact_passes.py'),
                       str(source), mode, str(output)]
            proc = subprocess.run(command, cwd=root, capture_output=True, timeout=120)
            if proc.returncode:
                return {'error': proc.stderr.decode(errors='replace')[-2000:], 'cli_ms': elapsed}
            record['passes'] = json.loads(proc.stdout)
        return record


def summarize(results: list[dict]) -> dict:
    sizes = sorted(r['bytes'] for r in results if 'bytes' in r)
    fits = sum(size <= LIMIT for size in sizes)
    return {
        'total': len(results), 'fits': fits, 'over': len(sizes) - fits,
        'failed': len(results) - len(sizes),
        'median': statistics.median(sizes) if sizes else None,
        'p90': sizes[math.ceil(len(sizes) * 0.9) - 1] if sizes else None,
        'max': max(sizes, default=None),
        'excess': sum(max(0, size - LIMIT) for size in sizes),
    }


def report(data: dict) -> str:
    lines = ['# Compact size (bytes)', '',
             '64 KiB = 65,536 bytes. Size only; no compilation or correctness checks.', '']
    labels = sorted(data['revisions'], key=lambda label: label != 'current')
    for label in labels:
        revision = data['revisions'][label]
        lines.append(f'- {label}: `{revision}`')
    lines += ['', '| Mode | Revision | Within limit | Over | Failed | Median | P90 | Max | Total excess |',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for mode in MODES:
        for label in labels:
            s = data['summary'][mode][label]
            stats = ' | '.join(str(s[k]) if s[k] is not None else '—'
                               for k in ('over', 'failed', 'median', 'p90', 'max', 'excess'))
            lines.append(f"| {mode} | {label} | {s['fits']}/{s['total']} "
                         f"({s['fits']/s['total']:.1%}) | {stats} |")
    for mode in MODES:
        rows = data['results'][mode]
        lines += ['', f'## {mode}', '']
        passes = [row['current']['passes'] for row in rows.values() if 'passes' in row['current']]
        if passes:
            lines += ['| Stage | Median bytes | Median saved vs previous |', '|---|---:|---:|']
            previous = None
            for key in ('full', 'pruned', 'whitespace', 'renamed', 'macros', 'final'):
                saved = statistics.median(p[previous] - p[key] for p in passes) if previous else '—'
                lines.append(f'| {key} | {statistics.median(p[key] for p in passes)} | {saved} |')
                previous = key
            lines.append('')
        if 'baseline' in data['revisions']:
            paired = [row for row in rows.values() if 'delta' in row]
            entered = sum(row['current']['bytes'] <= LIMIT < row['baseline']['bytes'] for row in paired)
            left = sum(row['baseline']['bytes'] <= LIMIT < row['current']['bytes'] for row in paired)
            lines += [f'Paired: {len(paired)}/{len(rows)}. Newly within limit: {entered}. '
                      f'Newly over limit: {left}. Δ = current − baseline.', '']
            changes = sorted((row['delta'], name) for name, row in rows.items() if 'delta' in row)
            for title, sign, entries in [('Largest reductions', -1, changes),
                                         ('Largest increases', 1, changes[::-1])]:
                examples = [f'`{name}` ({delta:+})' for delta, name in entries[:5] if sign * delta > 0]
                if examples:
                    lines += [f"{title}: {', '.join(examples)}", '']
        lines += ['<details><summary>Per solution (bytes)</summary>', '',
                  '| Problem | Current | Baseline | Δ | Current excess |', '|---|---:|---:|---:|---:|']
        for name, row in rows.items():
            size = row['current'].get('bytes')
            excess = max(0, size - LIMIT) if size is not None else '—'
            baseline = row['baseline'].get('bytes', 'FAIL') if 'baseline' in row else '—'
            delta = f"{row['delta']:+}" if 'delta' in row else '—'
            lines.append(f"| `{name}` | {size or 'FAIL'} | {baseline} | {delta} | {excess} |")
        lines += ['', '</details>', '']
    return '\n'.join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('problems', nargs='*')
    parser.add_argument('--baseline-root', type=Path, help='Separate Git checkout to compare')
    parser.add_argument('--passes', action='store_true', help='Also measure intermediate current outputs')
    parser.add_argument('--output', type=Path, default=ROOT / 'build/compact-size')
    parser.add_argument('-j', '--jobs', type=int, default=min(os.cpu_count() or 1, 8))
    args = parser.parse_args()
    available = {p.stem: p for p in SOLUTIONS.glob('*.py')}
    names = sorted(set(args.problems) or available.keys())
    if not names or args.jobs < 1:
        parser.error('Need at least one solution and one worker')
    if unknown := set(names) - available.keys():
        parser.error(f"Unknown problems: {', '.join(sorted(unknown))}")
    roots = {'current': ROOT}
    if args.baseline_root:
        roots['baseline'] = args.baseline_root.resolve()
    for root in roots.values():
        if not (root / 'competitive_transpiler/__main__.py').is_file():
            parser.error(f'No transpiler under {root}')
    results = {mode: {name: {} for name in names} for mode in MODES}
    data = {
        'limit_bytes': LIMIT, 'compact': True, 'bounds_check': 'off',
        'python': platform.python_version(), 'platform': platform.platform(), 'jobs': args.jobs,
        'revisions': {label: subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root,
                                                      text=True).strip() for label, root in roots.items()},
        'sources_sha256': {n: hashlib.sha256(available[n].read_bytes()).hexdigest() for n in names},
        'results': results,
    }
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        tasks = {pool.submit(measure, root, available[name], mode, args.passes and label == 'current'): (mode, name, label)
                 for name in names for mode in MODES for label, root in roots.items()}
        for index, task in enumerate(as_completed(tasks), 1):
            mode, name, label = tasks[task]
            record = results[mode][name][label] = task.result()
            if 'error' in record:
                print(mode, name, label, record['error'], file=sys.stderr)
            if index % 20 == 0 or index == len(tasks):
                print(f'{index}/{len(tasks)} conversions', flush=True)
    summaries = {}
    for mode, rows in results.items():
        for row in rows.values():
            if 'baseline' in row and all('bytes' in row[label] for label in roots):
                row['delta'] = row['current']['bytes'] - row['baseline']['bytes']
        summaries[mode] = {label: summarize([row[label] for row in rows.values()]) for label in roots}
    data['summary'] = summaries
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'results.json').write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    (args.output / 'summary.md').write_text(report(data), encoding='utf-8')
    print(json.dumps(summaries, indent=2))
    return int(any(s['current']['failed'] for s in summaries.values()))


if __name__ == '__main__':
    raise SystemExit(main())
