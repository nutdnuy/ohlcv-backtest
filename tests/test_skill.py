import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from support import BARS, SKILL


class TestSkill(unittest.TestCase):
    def test_installed_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            s = shutil.copytree(SKILL, root / ".agents/skills/ohlcv-backtest")
            doc = (s / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(doc.startswith("---\nname: ohlcv-backtest\ndescription: "))
            self.assertIn("license: MIT", doc.split("---", 2)[1].splitlines())
            self.assertEqual((s / "LICENSE").read_bytes(), (SKILL.parents[1] / "LICENSE").read_bytes())
            self.assertIn("references/input.md", doc)
            self.assertTrue((s / "references/input.md").is_file())
            cmd = [sys.executable, "-E", s / "scripts/backtest.py", "run",
                   "--config", s / "assets/example.json", "--bars", s / "assets/example.csv"]
            ok = subprocess.run([*cmd, "--out", "good"], cwd=root, capture_output=True)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(json.loads(ok.stdout)["data_kind"], "example")
            (s / "assets/example.csv").write_bytes(BARS.replace(b",1000", b",NaN"))
            bad = subprocess.run([*cmd, "--out", "bad"], cwd=root, capture_output=True)
            self.assertEqual((bad.returncode, json.loads(bad.stderr)["error"]), (2, "BAR"))
            self.assertFalse((root / "bad").exists())
