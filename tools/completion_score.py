"""Print the evidence-based acceptance score; optionally require a completed scope."""
import argparse
import json
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scorecard', type=Path, default=Path(__file__).resolve().parent.parent / 'docs/audit-2026-11-09/scorecard.json')
    parser.add_argument('--require-complete', choices=['local', 'production'])
    args = parser.parse_args(argv)
    data = json.loads(args.scorecard.read_text(encoding='utf-8'))
    rows = data['criteria']
    if len({r['id'] for r in rows}) != len(rows) or any(type(r['done']) is not bool or type(r['before']) is not bool for r in rows):
        parser.error('Scorecard has duplicate IDs or invalid status values.')
    for scope in ('local', 'production'):
        selected = [r for r in rows if scope == 'production' or r['scope'] == 'local']
        passed = sum(r['done'] for r in selected)
        print(f'{scope}: {passed}/{len(selected)} acceptance gates = {100 * passed / len(selected):.2f}%')
        print('Open: ' + ', '.join(r['id'] for r in selected if not r['done']))
    print(data['basis'])
    if args.require_complete:
        selected = [r for r in rows if args.require_complete == 'production' or r['scope'] == 'local']
        return int(not all(r['done'] for r in selected))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
