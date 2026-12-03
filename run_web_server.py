"""Start the website with an explicit workspace, before account modules load."""
import argparse
import os
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', help='Absolute folder containing your data and saved accounts')
    args = parser.parse_args(argv)
    selected = args.workspace if args.workspace is not None else os.environ.get('PERMITRAG_WORKSPACE')
    if not selected or not selected.strip():
        parser.error('Choose --workspace, or set PERMITRAG_WORKSPACE, before starting the website.')
    root = Path(selected).expanduser()
    if not root.is_absolute() or not root.is_dir():
        parser.error('The workspace must be an existing absolute folder path.')
    os.environ['PERMITRAG_WORKSPACE'] = str(root.resolve())
    # Account, password and signing-key paths are established during module imports.
    from src.web_server import main as serve
    return serve()


if __name__ == '__main__':
    raise SystemExit(main())
