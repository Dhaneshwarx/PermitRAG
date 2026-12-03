"""Real HTTP, passwords, local models and administrator lifecycle in a disposable workspace."""
import argparse
import http.client
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import secrets
import shutil
import tempfile
import threading


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-workspace', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--skip-quality', action='store_true',
                        help='Run the HTTP lifecycle only; omit the separate 20-question quality evaluation.')
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output / 'e2e.json').exists():
        parser.error('Choose a new output folder.')
    checks = []

    def check(label, condition):
        checks.append({'check': label, 'passed': bool(condition)})
        print(('PASS ' if condition else 'FAIL ') + label, flush=True)
        if not condition:
            raise AssertionError(label)

    try:
        with tempfile.TemporaryDirectory(prefix='permitrag-e2e-') as folder:
            root = Path(folder)
            os.environ['PERMITRAG_WORKSPACE'] = str(root)
            (root / 'data').mkdir()
            shutil.copytree(args.source_workspace / 'data/docs', root / 'data/docs',
                            ignore=shutil.ignore_patterns('*.backup-*', '*.pending'))
            shutil.copy2(args.source_workspace / 'data/users.json', root / 'data/users.json')
            shutil.copy2(args.source_workspace / 'data/access-policy.json', root / 'data/access-policy.json')
            (root / 'data/admins.json').write_text('["Dhanesh"]', encoding='utf-8')
            from src.authorization import load_users
            from src.credentials import create_credentials
            from src.ingest import main as ingest
            from src.evaluate import main as evaluate
            from src.web_server import Handler
            from src.answering import REFUSAL
            from http.server import HTTPServer
            users, rejected = load_users()
            check('Expected four accounts loaded', not rejected and set(users) == {'Dhanesh', 'Deepak', 'Arjun', 'Kavin'})
            passwords = {uid: secrets.token_urlsafe(12) for uid in users}
            for uid, password in passwords.items():
                create_credentials(uid, password)
            check('Real model ingestion', ingest() == 0)
            dataset = Path(__file__).resolve().parent.parent / 'examples/four-member-team/evaluation.json'
            if not args.skip_quality:
                quality_ok = evaluate(['--workspace', str(root), '--dataset', str(dataset),
                                       '--output', str(args.output / 'evaluation')]) == 0
                checks.append({'check': 'Company answer key: 20 live cases', 'passed': quality_ok})
                print(('PASS ' if quality_ok else 'FAIL ') + 'Company answer key; continuing independent HTTP checks.', flush=True)
            server = HTTPServer(('127.0.0.1', 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            cookies = {}

            def request(path, body=None, actor=None, include_origin=True):
                connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=180)
                headers = {'Content-Type': 'application/json'}
                if include_origin:
                    headers['Origin'] = 'http://127.0.0.1:' + str(server.server_port)
                if actor in cookies:
                    headers['Cookie'] = cookies[actor]
                connection.request('GET' if body is None else 'POST', path,
                                   None if body is None else json.dumps(body), headers)
                response = connection.getresponse()
                status, returned_headers, raw = response.status, dict(response.getheaders()), response.read()
                connection.close()
                return status, returned_headers, json.loads(raw) if raw else {}

            def login(uid, password, expected=200):
                status, headers, _ = request('/api/login', {'user_id': uid, 'password': password})
                check('Password login ' + uid + ' returns ' + str(expected), status == expected)
                if status == 200:
                    cookie = SimpleCookie(headers['Set-Cookie'])
                    cookies[uid] = 'permitrag=' + cookie['permitrag'].value
                    check('Session cookie protections ' + uid, 'HttpOnly' in headers['Set-Cookie'] and 'SameSite=Strict' in headers['Set-Cookie'])

            try:
                check('Anonymous request refused', request('/api/ask', {'question': 'Company information'})[0] == 401)
                check('Foreign-origin request refused', request('/api/login', {}, include_origin=False)[0] == 403)
                for uid in users:
                    login(uid, passwords[uid])
                    status, _, data = request('/api/session', actor=uid)
                    check('Session identity ' + uid, status == 200 and data['user']['user_id'] == uid)
                    status, _, data = request('/api/ask', {'question': 'When is the production deployment window?'}, uid)
                    allowed = uid in {'Dhanesh', 'Arjun'}
                    check('Real document permission ' + uid, status == 200 and
                          (('Tuesday from 7 PM to 8 PM' in data['answer'] and bool(data['sources'])) if allowed
                           else (data['answer'] == REFUSAL and not data['sources'])))
                login('Kavin', 'incorrect-password', 401)
                check('Intern cannot read admin documents', request('/api/admin/documents', actor='Kavin')[0] == 403)
                check('Intern cannot modify users', request('/api/admin/users', {'action': 'disable', 'user_id': 'Arjun'}, 'Kavin')[0] == 403)
                check('CEO can list accounts', request('/api/admin/users', actor='Dhanesh')[0] == 200)
                check('CEO can list documents', request('/api/admin/documents', actor='Dhanesh')[0] == 200)
                from src.index_integrity import source_snapshot, require_current_index
                original_documents = source_snapshot(root)
                check('Lifecycle document ID is unused',
                      not (root / 'data/docs/lifecycle-check.md').exists())
                document = ('---\ndoc_id: lifecycle-check\ntitle: Lifecycle check\ndepartment: Executive\n'
                            'clearance: 3\nallowed_roles: []\n---\n\n## Section 88.01\n\n'
                            'The fictional lifecycle check identifier is ROUNDTRIP-88.\n')
                for action in ('save', 'delete', 'reindex'):
                    check('Intern cannot ' + action + ' documents', request('/api/admin/documents',
                          {'action': action, 'doc_id': 'lifecycle-check', 'content': document}, 'Kavin')[0] == 403)
                check('Rejected intern changes leave sources and index untouched',
                      source_snapshot(root) == original_documents and not (root / 'data/index-dirty').exists())
                invalid = document.replace('doc_id: lifecycle-check', 'doc_id: wrong-document')
                check('Invalid header is rejected', request('/api/admin/documents',
                      {'action': 'save', 'doc_id': 'lifecycle-check', 'content': invalid}, 'Dhanesh')[0] == 400)
                check('Invalid save leaves sources and index untouched',
                      source_snapshot(root) == original_documents and not (root / 'data/index-dirty').exists())
                status, _, _ = request('/api/admin/documents', {'action': 'save', 'doc_id': 'lifecycle-check', 'content': document}, 'Dhanesh')
                check('Admin saves a document', status == 200)
                status, _, inventory = request('/api/admin/documents', actor='Dhanesh')
                check('Saved document appears exactly in the editor inventory', status == 200 and
                      inventory['needs_indexing'] and any(d['header']['doc_id'] == 'lifecycle-check' and
                      d['content'] == document for d in inventory['documents']))
                check('Pending edits block answers', request('/api/ask', {'question': 'What is Section 88.01?'}, 'Dhanesh')[0] == 503)
                check('Admin rebuild succeeds', request('/api/admin/documents', {'action': 'reindex'}, 'Dhanesh')[0] == 200)
                status, _, data = request('/api/ask', {'question': 'What is the identifier in Section 88.01?'}, 'Dhanesh')
                check('New document becomes searchable', status == 200 and 'ROUNDTRIP-88' in data['answer'])
                check('New answer cites the added document', 'lifecycle-check / Section 88.01' in data['sources'])
                status, _, data = request('/api/ask', {'question': 'What is the identifier in Section 88.01?'}, 'Kavin')
                check('New executive document remains inaccessible to the intern',
                      status == 200 and data['answer'] == REFUSAL and not data['sources'])
                revised = document.replace('ROUNDTRIP-88', 'ROUNDTRIP-89')
                check('Admin updates the saved document', request('/api/admin/documents',
                      {'action': 'save', 'doc_id': 'lifecycle-check', 'content': revised}, 'Dhanesh')[0] == 200)
                check('Updated content blocks old answers before rebuild',
                      request('/api/ask', {'question': 'What is Section 88.01?'}, 'Dhanesh')[0] == 503)
                check('Admin rebuild after edit',
                      request('/api/admin/documents', {'action': 'reindex'}, 'Dhanesh')[0] == 200)
                status, _, data = request('/api/ask', {'question': 'What is the identifier in Section 88.01?'}, 'Dhanesh')
                check('Updated document replaces the old answer', status == 200 and
                      'ROUNDTRIP-89' in data['answer'] and 'ROUNDTRIP-88' not in data['answer'] and
                      'lifecycle-check / Section 88.01' in data['sources'])
                check('Admin deletes a document', request('/api/admin/documents', {'action': 'delete', 'doc_id': 'lifecycle-check'}, 'Dhanesh')[0] == 200)
                check('Deletion blocks stale answers before rebuild',
                      request('/api/ask', {'question': 'What is Section 88.01?'}, 'Dhanesh')[0] == 503)
                check('Admin rebuild after delete', request('/api/admin/documents', {'action': 'reindex'}, 'Dhanesh')[0] == 200)
                status, _, data = request('/api/ask', {'question': 'What is Section 88.01?'}, 'Dhanesh')
                check('Deleted source cannot be retrieved', status == 200 and data['answer'] == REFUSAL and not data['sources'])
                status, _, inventory = request('/api/admin/documents', actor='Dhanesh')
                check('Deleted document is absent from the editor inventory', status == 200 and
                      not inventory['needs_indexing'] and
                      all(d['header']['doc_id'] != 'lifecycle-check' for d in inventory['documents']))
                require_current_index(root)
                check('Original documents and current index restored after lifecycle',
                      source_snapshot(root) == original_documents)
                new_password = secrets.token_urlsafe(12)
                account = {'action': 'create', 'user_id': 'LifecycleReader', 'department': 'Engineering',
                           'role': 'Intern', 'clearance': 0, 'password': new_password}
                check('Admin creates account', request('/api/admin/users', account, 'Dhanesh')[0] == 200)
                login('LifecycleReader', new_password)
                account.update(action='update', role='Engineer', clearance=2)
                check('Admin changes access', request('/api/admin/users', account, 'Dhanesh')[0] == 200)
                check('Access change revokes prior session', request('/api/session', actor='LifecycleReader')[0] == 401)
                replacement = secrets.token_urlsafe(12)
                check('Admin resets password', request('/api/admin/users', {'action': 'reset', 'user_id': 'LifecycleReader', 'password': replacement}, 'Dhanesh')[0] == 200)
                login('LifecycleReader', new_password, 401)
                login('LifecycleReader', replacement)
                check('Admin disables account', request('/api/admin/users', {'action': 'disable', 'user_id': 'LifecycleReader'}, 'Dhanesh')[0] == 200)
                check('Disabled account loses session', request('/api/session', actor='LifecycleReader')[0] == 401)
                login('LifecycleReader', replacement, 401)
                check('Sign out succeeds', request('/api/logout', {}, 'Arjun')[0] == 200)
                check('Signed-out token is rejected', request('/api/session', actor='Arjun')[0] == 401)
                # No guessed or real account password is used anywhere in this test.
                audit = (root / 'logs/audit.jsonl').read_text(encoding='utf-8')
                check('Audit contains no generated passwords or session tokens',
                      all(value not in audit for value in [*passwords.values(), new_password, replacement,
                                                          *[cookie.split('=', 1)[1] for cookie in cookies.values()]]))
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)
    except Exception as error:
        checks.append({'check': 'Execution completed', 'passed': False, 'error_type': type(error).__name__, 'detail': str(error)})
        print('Live check stopped: ' + type(error).__name__ + ': ' + str(error), flush=True)
    (args.output / 'e2e.json').write_text(json.dumps({'quality_included': not args.skip_quality,
                                                  'isolated_workspace': True,
                                                  'checks': checks, 'passed': sum(c['passed'] for c in checks),
                                                  'total': len(checks)}, indent=2), encoding='utf-8')
    return int(not checks or not all(check['passed'] for check in checks))


if __name__ == '__main__':
    raise SystemExit(main())
