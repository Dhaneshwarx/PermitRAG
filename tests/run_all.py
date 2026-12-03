"""Run every offline suite, plus local model checks with --live."""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

OFFLINE = ('test_loader_refusals', 'test_access_matrix', 'test_auth',
           'test_auth_breaks', 'test_signin', 'test_mcp', 'test_mcp_breaks')
LIVE = ('test_retrieval', 'test_answers', 'test_audit')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Also test Ollama and the ingested store')
    args = parser.parse_args()
    if os.environ.get('PERMITRAG_WORKSPACE') is not None:
        parser.error('Run sample regression tests with PERMITRAG_WORKSPACE unset.')
    root = Path(__file__).resolve().parent.parent
    commands = [[sys.executable, '-m', 'unittest', 'tests.test_passwords',
                 'tests.test_setup_password', 'tests.test_password_login', 'tests.test_cli_errors', 'tests.test_web', 'tests.test_workspace', 'tests.test_document_admin', 'tests.test_company_access', 'tests.test_junior_access', 'tests.test_user_admin', 'tests.test_web_markup', 'tests.test_reset_password', 'tests.test_conversation', 'tests.test_strict_evidence', 'tests.test_web_startup', 'tests.test_evaluate']]
    commands[0].append('tests.test_index_integrity')
    commands[0].append('tests.test_backup_workspace')
    commands[0].append('tests.test_token_uniqueness')
    commands[0].append('tests.test_selection_retry')
    commands[0].append('tests.test_vector_rebuild')
    commands[0].append('tests.test_stop_background_server')
    commands[0].append('tests.test_compose_verify')
    commands += [[sys.executable, '-m', 'tests.' + name]
                 for name in OFFLINE + (LIVE if args.live else ())]
    failed = []
    node = shutil.which('node')
    if node:
        commands.append([node, '--test', 'tests/test_conversation_ui.cjs'])
    else:
        failed.append('Node.js 22+ is required for the conversation UI checks')
    for command in commands:
        print('\nRunning ' + ' '.join(command[2:]), flush=True)
        if subprocess.run(command, cwd=root).returncode:
            failed.append(command[-1])
    print('\n' + ('FAILED: ' + ', '.join(failed) if failed else 'All requested suites passed.'))
    return bool(failed)


if __name__ == '__main__':
    sys.exit(main())
