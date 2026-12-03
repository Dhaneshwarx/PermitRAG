from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from src.authentication import authenticate
from src.issue_token import issue_token
from src import revocation


class TokenUniquenessTests(unittest.TestCase):
    def test_same_second_login_survives_other_session_logout(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            key = root / 'keys/token_key.txt'
            now = int(time.time())
            with patch.object(revocation, 'workspace_path', side_effect=lambda p: root / p):
                first = issue_token('Reader', now=now, key_path=key)
                second = issue_token('Reader', now=now, key_path=key)
                self.assertNotEqual(first, second)
                revocation.revoke_token(first)
                self.assertEqual(authenticate(first, now=now, key_path=key), (None, 'revoked'))
                self.assertEqual(authenticate(second, now=now, key_path=key), ('Reader', None))


if __name__ == '__main__':
    unittest.main()
