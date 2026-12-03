"""Check installed Python package versions against OSV; save a local JSON report."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import urllib.request


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    packages = sorted([{'name': d.metadata['Name'], 'version': d.version}
                       for d in importlib.metadata.distributions()], key=lambda p: p['name'].lower())
    if args.output.exists():
        parser.error('Choose a new output file.')
    payload = {'queries': [{'package': {'name': p['name'], 'ecosystem': 'PyPI'}, 'version': p['version']}
                           for p in packages]}
    try:
        request = urllib.request.Request('https://api.osv.dev/v1/querybatch', data=json.dumps(payload).encode(),
                                         headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        if len(data['results']) != len(packages):
            raise ValueError('Incomplete vulnerability database response.')
        if any(result.get('next_page_token') for result in data['results']):
            raise ValueError('Results require pagination; use a full OSV client to complete this scan.')
        findings = [{**p, 'vulnerabilities': r.get('vulns', [])} for p, r in zip(packages, data['results']) if r.get('vulns')]
        report = {'checked_utc': datetime.now(timezone.utc).isoformat(), 'source': 'https://api.osv.dev/v1/querybatch',
                  'packages': packages, 'findings': findings}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
        print(f'Checked {len(packages)} packages; {len(findings)} affected packages. Report: {args.output}')
        print('No findings means no matching OSV entries at scan time, not proof of absence of vulnerabilities.')
        return int(bool(findings))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('Dependency scan incomplete: ' + str(error))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
