"""Workspace startup checks use temporary files and never bind a network port."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from src.credentials import credential_path
from src import web_server as web
from src.web_startup import validate_web_workspace


PROJECT = Path(__file__).resolve().parent.parent
WORKER = {"user_id": "Worker", "role": "Engineer", "department": "Engineering", "clearance": 2}
INTERN = {"user_id": "Trainee", "role": "Intern", "department": "Engineering", "clearance": 0}


class WebWorkspaceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="permitrag-startup-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "workspace"
        (self.root / "data").mkdir(parents=True)
        self.users = self.root / "data/users.json"
        self.users.write_text(json.dumps([WORKER, INTERN]), encoding="utf-8")
        selected = patch.dict(os.environ, {"PERMITRAG_WORKSPACE": str(self.root)})
        selected.start()
        self.addCleanup(selected.stop)

    def add_credential_file(self, user_id):
        path = credential_path(user_id, directory=self.root / "keys/passwords")
        path.parent.mkdir(parents=True, exist_ok=True)
        # This preflight counts existing account files; it does not validate a password.
        path.write_text("{}", encoding="utf-8")
        return path

    def test_active_matching_files_are_counted_without_requiring_signing_key(self):
        self.add_credential_file("Worker")
        self.add_credential_file("RemovedUser")
        result = validate_web_workspace()
        self.assertEqual(result, {
            "workspace": str(self.root.resolve()), "active_users": 2, "password_accounts": 1,
        })
        self.assertFalse((self.root / "keys/token_key.txt").exists())
        self.assertFalse((self.root / "keys/revocations.sqlite3").exists())

    def test_missing_workspace_is_rejected_without_creating_it(self):
        missing = self.root / "missing"
        with patch.dict(os.environ, {"PERMITRAG_WORKSPACE": str(missing)}):
            with self.assertRaises(ValueError):
                validate_web_workspace()
        self.assertFalse(missing.exists())

    def test_file_cannot_be_used_as_workspace(self):
        with patch.dict(os.environ, {"PERMITRAG_WORKSPACE": str(self.users)}):
            with self.assertRaises(ValueError):
                validate_web_workspace()

    def test_missing_user_file_is_rejected(self):
        self.users.unlink()
        with self.assertRaises(ValueError):
            validate_web_workspace()

    def test_empty_user_list_is_rejected(self):
        self.users.write_text("[]", encoding="utf-8")
        self.add_credential_file("Worker")
        with self.assertRaises(ValueError):
            validate_web_workspace()

    def test_invalid_user_records_are_rejected(self):
        self.add_credential_file("Worker")
        cases = ["not-json", "{}", "[{}]", json.dumps([dict(WORKER, clearance=True)]),
                 json.dumps([WORKER, WORKER])]
        for content in cases:
            with self.subTest(content=content):
                self.users.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    validate_web_workspace()

    def test_no_credentials_is_rejected_without_creating_any(self):
        with self.assertRaises(ValueError):
            validate_web_workspace()
        self.assertFalse((self.root / "keys").exists())

    def test_orphan_credential_does_not_make_workspace_ready(self):
        self.add_credential_file("RemovedUser")
        with self.assertRaises(ValueError):
            validate_web_workspace()

    def test_directory_named_like_credential_does_not_count(self):
        path = credential_path("Worker", directory=self.root / "keys/passwords")
        path.mkdir(parents=True)
        with self.assertRaises(ValueError):
            validate_web_workspace()


class WebServerStartupTests(unittest.TestCase):
    def test_failed_preflight_prevents_binding(self):
        with patch.object(web, "validate_web_workspace", side_effect=ValueError("Select a configured workspace")), \
                patch.object(web, "HTTPServer") as server, patch.object(web.os, "chdir"), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(web.main(), 1)
        server.assert_not_called()

    def test_ready_workspace_starts_and_closes_server(self):
        summary = {"workspace": str(PROJECT), "active_users": 2, "password_accounts": 1}
        screen = io.StringIO()
        with patch.object(web, "validate_web_workspace", return_value=summary), \
                patch.object(web, "HTTPServer") as server, patch.object(web.os, "chdir"), \
                contextlib.redirect_stdout(screen), contextlib.redirect_stderr(io.StringIO()):
            server.return_value.serve_forever.side_effect = KeyboardInterrupt
            self.assertEqual(web.main(), 0)
        server.assert_called_once_with(("127.0.0.1", 8000), web.Handler)
        server.return_value.server_close.assert_called_once()
        self.assertIn(summary["workspace"], screen.getvalue())


class WebLauncherTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="permitrag-launcher-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.launcher = self.root / "run_web_server.py"
        shutil.copy2(PROJECT / "run_web_server.py", self.launcher)
        (self.root / "src").mkdir()
        (self.root / "src/__init__.py").write_text("", encoding="utf-8")
        (self.root / "src/web_server.py").write_text(
            "import json, os\n"
            "selected_at_import = os.environ.get('PERMITRAG_WORKSPACE')\n"
            "print(json.dumps({'import_workspace': selected_at_import}))\n"
            "def main():\n"
            "    print(json.dumps({'main_workspace': os.environ.get('PERMITRAG_WORKSPACE')}))\n"
            "    return 7\n", encoding="utf-8")
        self.workspace = self.root / "chosen workspace"
        self.workspace.mkdir()
        self.caller = self.root / "caller"
        self.caller.mkdir()

    def launch(self, arguments, inherited=None):
        environment = dict(os.environ)
        environment.pop("PERMITRAG_WORKSPACE", None)
        environment.pop("PYTHONPATH", None)
        if inherited is not None:
            environment["PERMITRAG_WORKSPACE"] = inherited
        return subprocess.run([sys.executable, str(self.launcher), *arguments], cwd=self.caller,
                              env=environment, capture_output=True, text=True, timeout=15)

    def assert_selected_before_import(self, result):
        self.assertEqual(result.returncode, 7, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(lines, [
            {"import_workspace": str(self.workspace.resolve())},
            {"main_workspace": str(self.workspace.resolve())},
        ])

    def test_explicit_workspace_is_selected_before_server_import(self):
        self.assert_selected_before_import(self.launch(["--workspace", str(self.workspace)]))

    def test_explicit_workspace_overrides_inherited_workspace(self):
        self.assert_selected_before_import(self.launch(["--workspace", str(self.workspace)], str(self.caller)))

    def test_explicit_environment_workspace_is_accepted(self):
        self.assert_selected_before_import(self.launch([], str(self.workspace)))

    def test_unselected_workspace_is_rejected_before_server_import(self):
        result = self.launch([])
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("workspace", result.stderr.lower())

    def test_invalid_workspace_is_rejected_before_server_import(self):
        for value in ("", "relative", str(self.root / "missing"), str(self.launcher)):
            with self.subTest(value=value):
                result = self.launch(["--workspace", value])
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
