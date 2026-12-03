import tempfile
import unittest
from pathlib import Path
from src.index_integrity import source_snapshot, publish_snapshot, require_current_index


class IndexIntegrityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'data/docs').mkdir(parents=True)
        self.document = self.root / 'data/docs/policy.md'
        self.document.write_text('Reviewed source.', encoding='utf-8')

    def test_missing_manifest_refuses(self):
        with self.assertRaises(RuntimeError):
            require_current_index(self.root)

    def test_manual_content_and_permission_edit_refuses(self):
        publish_snapshot(self.root, source_snapshot(self.root))
        require_current_index(self.root)
        self.document.write_text('clearance: 3\nChanged permission.', encoding='utf-8')
        with self.assertRaises(RuntimeError):
            require_current_index(self.root)

    def test_deleted_or_added_document_refuses(self):
        publish_snapshot(self.root, source_snapshot(self.root))
        self.document.unlink()
        with self.assertRaises(RuntimeError):
            require_current_index(self.root)
        (self.root / 'data/docs/new.md').write_text('New source.', encoding='utf-8')
        with self.assertRaises(RuntimeError):
            require_current_index(self.root)

    def test_changes_during_rebuild_do_not_publish(self):
        snapshot = source_snapshot(self.root)
        self.document.write_text('Changed during rebuild.', encoding='utf-8')
        with self.assertRaises(RuntimeError):
            publish_snapshot(self.root, snapshot)
        self.assertFalse((self.root / 'data/index-manifest.json').exists())

    def test_dirty_marker_takes_precedence(self):
        publish_snapshot(self.root, source_snapshot(self.root))
        (self.root / 'data/index-dirty').write_text('pending', encoding='utf-8')
        with self.assertRaises(RuntimeError):
            require_current_index(self.root)

    def test_empty_admin_index_can_be_verified(self):
        self.document.unlink()
        publish_snapshot(self.root, source_snapshot(self.root))
        require_current_index(self.root)


if __name__ == '__main__':
    unittest.main()
