"""Bind an index to the exact reviewed Markdown files that produced it."""
import hashlib
import json
import os
from pathlib import Path


def source_snapshot(root):
    folder = Path(root) / 'data/docs'
    if not folder.is_dir():
        raise ValueError('Document directory is missing. Rebuild the index.')
    documents = []
    for path in sorted(folder.glob('*.md')):
        if path.is_symlink():
            raise ValueError('Document symlinks are not supported.')
        documents.append({'name': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    return {'schema': 1, 'embedding_model': 'bge-m3', 'vector_size': 1024,
            'chunking_version': 1, 'documents': documents}


def publish_snapshot(root, expected):
    if source_snapshot(root) != expected:
        raise RuntimeError('Documents changed during indexing. Rebuild again.')
    path = Path(root) / 'data/index-manifest.json'
    temporary = path.with_suffix('.pending')
    temporary.write_text(json.dumps(expected, sort_keys=True), encoding='utf-8')
    os.replace(temporary, path)


def require_current_index(root):
    root = Path(root)
    if (root / 'data/index-dirty').exists():
        raise RuntimeError('Document index needs rebuilding.')
    try:
        with (root / 'data/index-manifest.json').open('rb') as stream:
            raw = stream.read(4_000_001)
        if len(raw) > 4_000_000 or json.loads(raw) != source_snapshot(root):
            raise ValueError('Index manifest differs from current sources.')
    except (OSError, ValueError, TypeError, RecursionError) as error:
        raise RuntimeError('Document index is missing or stale. Rebuild it before asking questions.') from error
