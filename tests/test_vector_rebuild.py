import tempfile
from pathlib import Path
import unittest
from qdrant_client import QdrantClient
from src.vector_store import COLLECTION_NAME, VECTOR_SIZE, rebuild_collection, store_chunks


class VectorRebuildTests(unittest.TestCase):
    def test_repeated_disk_rebuilds_remove_old_permissions_and_release_handles(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'index'
            for cycle in range(4):
                client = QdrantClient(path=str(path))
                try:
                    rebuild_collection(client)
                    self.assertEqual(client.count(COLLECTION_NAME, exact=True).count, 0)
                    store_chunks(client, [{'chunk_id': 'policy#1', 'clearance': cycle}], [[0.1] * VECTOR_SIZE])
                    points, _ = client.scroll(COLLECTION_NAME, with_payload=True)
                    self.assertEqual([point.payload['clearance'] for point in points], [cycle])
                finally:
                    client.close()
            # TemporaryDirectory cleanup also verifies Windows file handles closed.


if __name__ == '__main__':
    unittest.main()
