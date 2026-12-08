"""Exercise Windows shutdown selection with fake processes; never stop live apps."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parent.parent
POWERSHELL = shutil.which("powershell.exe")
HARNESS = r'''
$fixture = Get-Content -LiteralPath $env:PERMITRAG_STOP_TEST_FIXTURE -Raw | ConvertFrom-Json
function Get-CimInstance {
    param($ClassName, $Filter)
    if ($Filter -like 'ProcessId = *') { return $fixture.parent }
    if ($Filter -like 'ParentProcessId = *') { return $fixture.children }
    throw 'Unexpected process lookup in test.'
}
function Stop-Process {
    param([int]$Id, [string]$ErrorAction)
    Add-Content -LiteralPath $env:PERMITRAG_STOP_TEST_CALLS -Value $Id
}
try {
    & $env:PERMITRAG_STOP_TEST_SCRIPT -CheckOnly:([bool]$fixture.check_only)
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
'''


@unittest.skipUnless(os.name == "nt" and POWERSHELL, "Windows PowerShell required")
class StopBackgroundServerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="permitrag-stop-")
        self.addCleanup(temporary.cleanup)
        # Full path: GitHub's Windows TEMP uses a short 8.3 name (RUNNER~1) that PowerShell expands.
        self.root = Path(temporary.name).resolve()
        (self.root / "tools").mkdir()
        (self.root / "logs").mkdir()
        self.script = self.root / "tools/stop_background_server.ps1"
        shutil.copy2(PROJECT / "tools/stop_background_server.ps1", self.script)
        (self.root / "logs/web-server.pid").write_text("4000001", encoding="ascii")
        self.harness = self.root / "harness.ps1"
        self.harness.write_text(HARNESS, encoding="utf-8")
        self.calls = self.root / "stopped.txt"
        self.parent = {
            "ProcessId": 4000001,
            "Name": "python.exe",
            "ExecutablePath": str(self.root / ".venv/Scripts/python.exe"),
            "CommandLine": 'python.exe run_web_server.py --workspace "C:\\PrivateWorkspace"',
        }
        self.worker = dict(self.parent, ProcessId=4000002)
        self.console = {
            "ProcessId": 4000003,
            "Name": "conhost.exe",
            "ExecutablePath": str(Path(os.environ["SystemRoot"]) / "System32/conhost.exe"),
            "CommandLine": "conhost.exe 0x4",
        }

    def run_helper(self, children, *, parent=None, check_only=False, missing_parent=False):
        fixture = self.root / "fixture.json"
        fixture.write_text(json.dumps({
            "parent": None if missing_parent else (parent or self.parent),
            "children": children,
            "check_only": check_only,
        }), encoding="utf-8")
        environment = dict(os.environ, PERMITRAG_STOP_TEST_FIXTURE=str(fixture),
                           PERMITRAG_STOP_TEST_CALLS=str(self.calls),
                           PERMITRAG_STOP_TEST_SCRIPT=str(self.script))
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-File", str(self.harness)],
            env=environment, text=True, capture_output=True, timeout=20,
        )
        stopped = self.calls.read_text().splitlines() if self.calls.exists() else []
        return result, stopped

    def test_system_console_is_ignored_and_only_server_processes_stop(self):
        result, stopped = self.run_helper([self.console, self.worker])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(stopped, ["4000002", "4000001"])

    def test_check_only_never_stops_a_process(self):
        result, stopped = self.run_helper([self.console, self.worker], check_only=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(stopped, [])
        self.assertIn("4000002, 4000001", result.stdout)
        self.assertIn("Check only; nothing stopped", result.stdout)

    def test_unknown_child_refuses_before_stopping_any_process(self):
        unknown = dict(self.worker, Name="unrelated.exe")
        result, stopped = self.run_helper([self.worker, unknown])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unexpected child process", result.stderr)
        self.assertEqual(stopped, [])

    def test_console_name_outside_windows_system_folder_is_rejected(self):
        impostor = dict(self.console, ExecutablePath=str(self.root / "conhost.exe"))
        result, stopped = self.run_helper([self.worker, impostor])
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(stopped, [])

    def test_unrelated_python_child_is_rejected(self):
        unrelated = dict(self.worker, CommandLine="python.exe other_app.py")
        result, stopped = self.run_helper([unrelated])
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(stopped, [])

    def test_reused_parent_pid_is_rejected(self):
        unrelated = dict(self.parent, ExecutablePath=str(self.root / "other/python.exe"))
        result, stopped = self.run_helper([self.worker], parent=unrelated)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not match", result.stderr)
        self.assertEqual(stopped, [])

    def test_already_stopped_server_is_reported_without_stops(self):
        result, stopped = self.run_helper([], missing_parent=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("already stopped", result.stdout)
        self.assertEqual(stopped, [])


if __name__ == "__main__":
    unittest.main()
