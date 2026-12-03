"""Read-only workspace diagnostics; never prints passwords, keys, or document text."""
import argparse
import json
import os
from pathlib import Path
import urllib.error
import urllib.request


def inspect_workspace(root, check_models=True):
    from src.authorization import load_users
    from src.credentials import credential_path
    from src.document_loader import load_all_documents
    from src.chunker import make_chunks
    from src.index_integrity import require_current_index
    checks = []

    def record(name, operation):
        try:
            detail = operation()
            checks.append({'check': name, 'ok': True, 'detail': detail})
        except Exception as error:
            checks.append({'check': name, 'ok': False, 'detail': str(error)})

    def accounts():
        users, rejected = load_users(root / 'data/users.json')
        if rejected or not users:
            raise ValueError('Active account records are empty or invalid.')
        missing = [name for name in users if not credential_path(name, root / 'keys/passwords').is_file()]
        if missing:
            raise ValueError('Password files missing for ' + ', '.join(missing))
        return str(len(users)) + ' active accounts have password files; password correctness is not tested.'

    def documents():
        docs, rejected = load_all_documents(root / 'data/docs')
        if rejected or not docs:
            raise ValueError('Documents are absent or invalid: ' + str(rejected))
        count = sum(len(make_chunks(d)) for d in docs)
        return str(len(docs)) + ' valid Markdown documents; ' + str(count) + ' source chunks.'

    def index():
        require_current_index(root)
        return 'Source fingerprint matches. Database contents are checked by src.evaluate.'

    def models():
        with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=5) as response:
            data = json.load(response)
        names = {m['name'] for m in data.get('models', [])}
        required = {'bge-m3:latest', 'qwen3.5:4b'}
        missing = required - names
        if missing:
            raise ValueError('Ollama models missing: ' + ', '.join(sorted(missing)))
        return 'Ollama responds and both required models are installed; generation is not tested.'

    record('accounts', accounts)
    record('documents', documents)
    record('index', index)
    if check_models:
        record('models', models)
    return {'workspace': str(root), 'ok': all(c['ok'] for c in checks), 'checks': checks}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--skip-models', action='store_true')
    args = parser.parse_args(argv)
    if not args.workspace.is_absolute() or not args.workspace.is_dir():
        parser.error('Workspace must be an existing absolute directory.')
    os.environ['PERMITRAG_WORKSPACE'] = str(args.workspace.resolve())
    result = inspect_workspace(args.workspace.resolve(), not args.skip_models)
    print(json.dumps(result, indent=2))
    return int(not result['ok'])


if __name__ == '__main__':
    raise SystemExit(main())
