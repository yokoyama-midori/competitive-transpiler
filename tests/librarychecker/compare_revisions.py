"""Compare two transpiler revisions on shared Library Checker test cases."""
import json
import sys
from pathlib import Path


def main(root: Path) -> None:
    print('### Transpiler revision comparison')
    print()
    print('Times sum test cases where both revisions passed. The current revision runs first; load and execution order may affect timings.')
    print()
    print('| Solution | Baseline status | Current status | Shared AC | Baseline (s) | Current (s) | Baseline / current |')
    print('|---|---|---|---:|---:|---:|---:|')
    paths = sorted(root.rglob('current.json'))
    if not paths:
        raise ValueError('No revision comparison artifacts')
    for path in paths:
        current = json.loads(path.read_text())['files']
        baseline = json.loads(path.with_name('baseline.json').read_text())['files']
        if current.keys() != baseline.keys():
            raise ValueError(f'Different solutions in {path.parent}')
        for name, current_file in sorted(current.items()):
            old_file = baseline[name]
            current_verification, = current_file['verifications']
            old_verification, = old_file['verifications']
            new_cases = {case['name']: case for case in current_verification.get('testcases', [])}
            old_cases = {case['name']: case for case in old_verification.get('testcases', [])}
            if new_cases and old_cases and (new_cases.keys() != old_cases.keys() or current_file['testdata_hash'] != old_file['testdata_hash']):
                raise ValueError(f'Different test data for {name}')
            pairs = [(case['elapsed'], old_cases[key]['elapsed']) for key, case in new_cases.items()
                     if case['status'] == 'AC' and key in old_cases and old_cases[key]['status'] == 'AC']
            new_time = sum(new for new, _ in pairs)
            old_time = sum(old for _, old in pairs)
            ratio = f'{old_time / new_time:.2f}x' if new_time else '—'
            print(f'| {Path(name).stem} | {old_verification["status"]} | {current_verification["status"]} | {len(pairs)} | {old_time:.3f} | {new_time:.3f} | {ratio} |')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
