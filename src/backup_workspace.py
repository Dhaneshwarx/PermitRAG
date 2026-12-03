"""Back up source documents and accounts; restore only into a new workspace."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

MAX_BYTES = 100_000_000
MAX_FILES = 10_000
CONTROL_FILES = {'data/users.json', 'data/admins.json', 'data/access-policy.json'}


def allowed_name(name):
    if not isinstance(name, str) or '\\' in name or '\x00' in name:
        return False
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or str(path) != name:
        return False
    return (name in CONTROL_FILES or
            (len(path.parts) == 3 and path.parts[:2] == ('data', 'docs') and
             re.fullmatch(r'[a-zA-Z0-9_-]+\.md', path.name) is not None) or
            re.fullmatch(r'keys/passwords/[a-f0-9]{64}\.json', name) is not None)


def source_files(root):
    paths = [root / name for name in sorted(CONTROL_FILES) if (root / name).is_file()]
    paths += sorted((root / 'data/docs').glob('*.md'))
    paths += sorted((root / 'keys/passwords').glob('*.json'))
    if not (root / 'data/users.json').is_file() or len(paths) > MAX_FILES:
        raise ValueError('Workspace is missing users.json or exceeds the backup file limit.')
    for path in paths:
        if (path.is_symlink() or not path.resolve().is_relative_to(root.resolve()) or
                not allowed_name(path.relative_to(root).as_posix())):
            raise ValueError('Unsupported or unsafe workspace file: ' + path.name)
    return paths


def backup(root, archive):
    root, archive = Path(root).resolve(), Path(archive).absolute()
    if archive.exists() or archive.resolve().is_relative_to(root):
        raise ValueError('Use a new archive path outside the workspace being backed up.')
    paths = source_files(root)
    if sum(p.stat().st_size for p in paths) > MAX_BYTES:
        raise ValueError('Backup exceeds the 100 MB limit.')
    blobs = {p.relative_to(root).as_posix(): p.read_bytes() for p in paths}
    if sum(map(len, blobs.values())) > MAX_BYTES:
        raise ValueError('Workspace changed while reading; backup exceeds the limit.')
    hashes = {name: hashlib.sha256(value).hexdigest() for name, value in blobs.items()}
    current_paths = source_files(root)
    if {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in current_paths} != hashes:
        raise RuntimeError('Workspace changed during backup. Stop all writers and retry.')
    manifest = {'schema': 1, 'created_utc': datetime.now(timezone.utc).isoformat(), 'files': hashes}
    archive.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(archive, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'wb') as stream, zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as target:
        target.writestr('manifest.json', json.dumps(manifest, sort_keys=True))
        for name, value in blobs.items():
            target.writestr(name, value)
    return len(blobs)


def restore(archive, destination):
    archive, destination = Path(archive), Path(destination).absolute()
    if destination.exists() or not destination.parent.is_dir():
        raise ValueError('Restore destination must not exist, and its parent must already exist.')
    if archive.stat().st_size > MAX_BYTES + 10_000_000:
        raise ValueError('Archive exceeds the size limit.')
    with zipfile.ZipFile(archive) as source:
        members = source.infolist()
        names = [member.filename for member in members]
        if (len(members) > MAX_FILES + 1 or len(set(names)) != len(names) or
                sum(member.file_size for member in members) > MAX_BYTES + 2_000_000):
            raise ValueError('Archive has duplicate entries or exceeds limits.')
        for member in members:
            if (member.is_dir() or stat.S_ISLNK(member.external_attr >> 16) or
                    (member.filename != 'manifest.json' and not allowed_name(member.filename))):
                raise ValueError('Archive contains an unsafe path or unsupported entry.')
        manifest = json.loads(source.read('manifest.json'))
        if (not isinstance(manifest, dict) or manifest.get('schema') != 1 or
                not isinstance(manifest.get('files'), dict) or
                set(manifest['files']) != set(names) - {'manifest.json'} or
                'data/users.json' not in manifest['files']):
            raise ValueError('Invalid backup manifest.')
        blobs = {name: source.read(name) for name in manifest['files']}
        if any(hashlib.sha256(value).hexdigest() != manifest['files'][name] for name, value in blobs.items()):
            raise ValueError('Backup checksum mismatch; nothing restored.')
    # Validation above completes before creating or writing the destination.
    destination.mkdir(mode=0o700, exist_ok=False)
    for name, value in blobs.items():
        path = destination / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(value)
    (destination / 'data/docs').mkdir(parents=True, exist_ok=True)
    (destination / 'data/index-dirty').write_text('Restored sources require a new index.', encoding='utf-8')
    (destination / '.gitignore').write_text('*\n', encoding='utf-8')
    return len(blobs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    create = commands.add_parser('create')
    create.add_argument('--workspace', required=True, type=Path)
    create.add_argument('--archive', required=True, type=Path)
    recover = commands.add_parser('restore')
    recover.add_argument('--archive', required=True, type=Path)
    recover.add_argument('--destination', required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'create':
            if not args.workspace.is_absolute() or not args.workspace.is_dir():
                raise ValueError('Use an existing absolute workspace directory.')
            count = backup(args.workspace, args.archive)
            print(f'Backed up {count} document/account files to {args.archive}.')
            print('Private, unencrypted backup: it contains password hashes. Keep it outside Git and shared folders.')
        else:
            if not args.destination.is_absolute():
                raise ValueError('Use an absolute restore destination.')
            count = restore(args.archive, args.destination)
            print(f'Restored {count} files to {args.destination}. Set PERMITRAG_WORKSPACE and run src.ingest.')
            print('Signing keys, sessions, audit logs, and the vector index are not restored. All users must sign in again.')
        return 0
    except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile) as error:
        print('Backup/restore stopped: ' + str(error))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
