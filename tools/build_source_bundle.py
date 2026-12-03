"""Package public project source, excluding credentials, logs, indexes and personal files."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

SOURCE_DIRS = ('src', 'tests', 'web', 'docs', 'examples', 'tools', '.github')
EXTENSIONS = {'.py', '.cjs', '.js', '.css', '.html', '.md', '.txt', '.json', '.csv', '.yml', '.yaml', '.ps1', '.cmd', '.lock'}
ROOT_FILES = ('.gitignore', 'README.md', 'requirements.txt', 'requirements.lock',
              'run_web_server.py', 'run_mcp_server.py', 'start-company.cmd', 'start-practice.cmd')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path, help='New artifact directory')
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    output = args.output.resolve()
    if output.exists():
        parser.error('Choose a new artifact directory; existing artifacts are never overwritten.')
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0')
    if any(name.startswith(('keys/', 'logs/', 'qdrant_data/')) for name in tracked):
        parser.error('Runtime/private paths are tracked in Git; inspect and correct before packaging.')
    paths = {root / name for name in ROOT_FILES if (root / name).is_file()}
    paths.update(root / name for name in tracked if name.startswith('data/') and (root / name).is_file())
    for directory in SOURCE_DIRS:
        paths.update(p for p in (root / directory).rglob('*') if p.is_file() and p.suffix in EXTENSIONS
                     and '__pycache__' not in p.parts and not any(part.endswith('.backup') for part in p.parts))
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            parser.error('Source includes an unsafe link: ' + str(path))
    blobs = {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(paths)}
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    manifest = {'base_commit': revision, 'includes_uncommitted_changes': True,
                'scope': 'Local source snapshot; not a production deployment or tagged release.',
                'files': {name: {'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest()}
                          for name, blob in blobs.items()}}
    output.mkdir(parents=True, exist_ok=False)
    manifest_bytes = (json.dumps(manifest, indent=2) + '\n').encode('utf-8')
    (output / 'SOURCE_MANIFEST.json').write_bytes(manifest_bytes)
    archive = output / 'PermitRAG-source.zip'
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as target:
        for name, blob in blobs.items():
            target.writestr('PermitRAG/' + name, blob)
        target.writestr('SOURCE_MANIFEST.json', manifest_bytes)
    with zipfile.ZipFile(archive) as target:
        if target.testzip() is not None:
            raise RuntimeError('Archive verification failed.')
        for name, expected in manifest['files'].items():
            if hashlib.sha256(target.read('PermitRAG/' + name)).hexdigest() != expected['sha256']:
                raise RuntimeError('Archive checksum mismatch: ' + name)
    code = ['# PermitRAG complete runtime code', '',
            'These are complete files from the audited working tree, not patch snippets. The ZIP also contains all tests, '
            'synthetic documents and the execution guide. Public hosting remains unimplemented. '
            'Replace only the named project files; never copy private keys or workspace data into the repository.', '']
    fence = chr(96) * 4
    for name, blob in blobs.items():
        if name.startswith(('src/', 'web/', 'tools/', '.github/')) or name in ROOT_FILES and name != 'README.md':
            language = {'.py': 'python', '.js': 'javascript', '.html': 'html', '.css': 'css', '.yml': 'yaml',
                        '.ps1': 'powershell', '.cmd': 'bat'}.get(Path(name).suffix, 'text')
            code += ['## ' + name, '', fence + language, blob.decode('utf-8').rstrip(), fence, '']
    (output / 'COMPLETE_CODE.md').write_text('\n'.join(code), encoding='utf-8')
    for name in ('AUDIT.md', 'EXECUTION_GUIDE.md', 'scorecard.json'):
        (output / name).write_bytes((root / 'docs/audit-2026-11-09' / name).read_bytes())
    (output / 'SHA256SUMS.txt').write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + '  ' + archive.name + '\n', encoding='utf-8')
    print(f'Verified source bundle: {len(blobs)} files, {archive.stat().st_size} bytes.')
    print('Saved audit, guide, complete runtime code, source ZIP and checksum manifest in ' + str(output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
