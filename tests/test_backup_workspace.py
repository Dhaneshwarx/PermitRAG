import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from src.backup_workspace import backup, restore


class BackupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.workspace = self.root / 'source'
        (self.workspace / 'data/docs').mkdir(parents=True)
        (self.workspace / 'data/users.json').write_text('[]', encoding='utf-8')
        (self.workspace / 'data/docs/policy.md').write_text('Source content', encoding='utf-8')
        (self.workspace / 'keys').mkdir()
        (self.workspace / 'keys/token_key.txt').write_text('Must not be copied', encoding='utf-8')
        self.archive = self.root / 'backup.zip'
        self.destination = self.root / 'recovered'

    def test_roundtrip_preserves_sources_but_invalidates_sessions_and_index(self):
        self.assertEqual(backup(self.workspace, self.archive), 2)
        self.assertEqual(restore(self.archive, self.destination), 2)
        self.assertEqual((self.destination / 'data/docs/policy.md').read_text(), 'Source content')
        self.assertFalse((self.destination / 'keys/token_key.txt').exists())
        self.assertTrue((self.destination / 'data/index-dirty').exists())

    def test_never_overwrites_archive_or_existing_workspace(self):
        backup(self.workspace, self.archive)
        with self.assertRaises(ValueError):
            backup(self.workspace, self.archive)
        with self.assertRaises(ValueError):
            restore(self.archive, self.workspace)

    def test_password_credentials_survive_restore_without_signing_key(self):
        from src.credentials import create_credentials, check_credentials
        directory = self.workspace / 'keys/passwords'
        create_credentials('RecoveryReader', 'Recovery test 123', directory=directory)
        backup(self.workspace, self.archive)
        restore(self.archive, self.destination)
        self.assertTrue(check_credentials('RecoveryReader', 'Recovery test 123', directory=self.destination / 'keys/passwords'))
        self.assertFalse(check_credentials('RecoveryReader', 'wrong', directory=self.destination / 'keys/passwords'))
        self.assertFalse((self.destination / 'keys/token_key.txt').exists())

    def test_path_traversal_rejected_before_destination_exists(self):
        with zipfile.ZipFile(self.archive, 'w') as z:
            z.writestr('../escape', 'bad')
            z.writestr('manifest.json', '{}')
        with self.assertRaises(ValueError):
            restore(self.archive, self.destination)
        self.assertFalse(self.destination.exists())

    def test_bad_checksum_rejected_before_destination_exists(self):
        with zipfile.ZipFile(self.archive, 'w') as z:
            z.writestr('data/users.json', '[]')
            z.writestr('manifest.json', json.dumps({'schema': 1, 'files': {'data/users.json': '0' * 64}}))
        with self.assertRaisesRegex(ValueError, 'checksum'):
            restore(self.archive, self.destination)
        self.assertFalse(self.destination.exists())

    def test_signing_key_in_archive_is_rejected(self):
        with zipfile.ZipFile(self.archive, 'w') as z:
            z.writestr('keys/token_key.txt', 'bad')
        with self.assertRaises(ValueError):
            restore(self.archive, self.destination)


if __name__ == '__main__':
    unittest.main()
