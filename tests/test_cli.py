import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import BARS, CONFIG, SKILL


class TestCLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-E", SKILL / "scripts/backtest.py", *args],
            cwd=self.root, capture_output=True,
        )

    def call(self, *args):
        return self.invoke(*args, "--config", SKILL / "assets/example.json",
                           "--bars", SKILL / "assets/example.csv")

    def test_replay(self):
        v = self.call("validate")
        self.assertEqual(v.returncode, 0, v.stderr)
        self.assertEqual(json.loads(v.stdout), dict(status="valid", symbol="DEMO",
            start="2026-01-08", end="2026-01-12", warmup_rows=3, evaluation_rows=3,
            warnings=["SESSION_CALENDAR_UNVERIFIED", "SYMBOL_DECLARED_ONLY"]))
        self.assertEqual(list(self.root.iterdir()), [])
        a, b = self.root / "run a", self.root / "run b"
        first = self.call("run", "--out", a)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, (a/"summary.json").read_bytes())
        result = json.loads(first.stdout)
        self.assertEqual(result["strategy"], dict(ending_equity="720.6755",
            total_return="-0.2793245", max_drawdown="-0.509698", fees_paid="17.1745",
            closed_trades=1, open_qty="0"))
        self.assertEqual(result["benchmark"], dict(ending_equity="980.302",
            total_return="-0.019698", max_drawdown="-0.607698", fees_paid="9.898",
            closed_trades=0, open_qty="49"))
        manifest = json.loads((a/"manifest.json").read_bytes())
        self.assertEqual(manifest["config"], json.loads(CONFIG))
        self.assertEqual(manifest["engine_version"], "0.1.0")
        self.assertEqual(manifest["bars_sha256"], hashlib.sha256(BARS).hexdigest())
        self.assertEqual(manifest["config_sha256"], hashlib.sha256(CONFIG).hexdigest())
        self.assertEqual((a/"equity.csv").read_text().splitlines()[-1],
                         "2026-01-12,720.6755,980.302")
        self.assertEqual((a/"fills.csv").read_text().splitlines()[1],
                         "strategy,2026-01-07,2026-01-08,BUY,49,20.2,9.898")
        self.assertEqual(self.call("run", "--out", b).returncode, 0)
        blocked = self.call("run", "--out", a)
        self.assertEqual((blocked.returncode, json.loads(blocked.stderr)["error"]),
                         (2, "OUTPUT_EXISTS"))
        self.assertEqual({p.name for p in a.iterdir()},
                         {"summary.json", "manifest.json", "fills.csv", "equity.csv"})
        for p in a.iterdir():
            self.assertEqual(p.read_bytes(), (b/p.name).read_bytes())

    def test_error_contract(self):
        for args, code in [
            (["validate", "--extra"], "CONFIG"),
            (["validate", "--out", "unexpected"], "CONFIG"),
            (["run", "--out", self.root / "nested/out", "--bars", "absent",
              "--config", SKILL / "assets/example.json"], "IO"),
        ]:
            with self.subTest(args=args):
                result = self.invoke(*args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(json.loads(result.stderr)["error"], code)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_manifest_preserves_input_and_benchmark_has_no_signal_date(self):
        cfg = self.root / "config"
        raw = CONFIG.replace(b'"1000"', b'"1000.000"')
        cfg.write_bytes(raw)
        dest = self.root / "run"
        result = self.invoke("run", "--config", cfg, "--bars", SKILL / "assets/example.csv",
                             "--out", dest)
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((dest/"manifest.json").read_bytes())
        self.assertEqual(manifest["config"], json.loads(raw))
        self.assertEqual((dest/"fills.csv").read_text().splitlines()[-1],
                         "benchmark,,2026-01-08,BUY,49,20.2,9.898")

    def test_validation_precedes_simulation(self):
        config = self.root / "config"
        config.write_bytes(CONFIG.replace(b'"1000"', b'"0.01"'))
        args = ["--config", config, "--bars", SKILL / "assets/example.csv"]
        valid = self.invoke("validate", *args)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        result = self.invoke("run", *args, "--out", self.root/"out")
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertEqual(json.loads(result.stderr)["error"], "INSUFFICIENT_CASH")
        self.assertFalse((self.root/"out").exists())

    def test_overflow_is_a_structured_failure(self):
        bars = self.root / "bars"
        bars.write_bytes(BARS.replace(b",10,11,9,10,", b",10,1e1000000,9,1e1000000,"))
        result = self.invoke("run", "--out", self.root/"out", "--config",
                             SKILL/"assets/example.json", "--bars", bars)
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertEqual(json.loads(result.stderr)["error"], "BAR")
        self.assertFalse((self.root/"out").exists())

    def test_collision_during_write_only_removes_own_files(self):
        from unittest.mock import patch
        from backtest import _write_run

        dest = self.root / "out"
        real_open = Path.open

        def collision(path, *args, **kwargs):
            if path.name == "second":
                with real_open(path, "xb") as other:
                    other.write(b"another writer")
            return real_open(path, *args, **kwargs)

        with patch.object(Path, "open", collision), self.assertRaises(FileExistsError):
            _write_run(dest, {"first": b"own", "second": b"own"})
        self.assertEqual(list(dest.iterdir()), [dest/"second"])
        self.assertEqual((dest/"second").read_bytes(), b"another writer")

    def test_broken_stdout(self):
        import os

        for command in ("validate", "run"):
            with self.subTest(command=command):
                reader, writer = os.pipe()
                os.close(reader)
                args = [sys.executable, "-E", SKILL/"scripts/backtest.py", command,
                        "--config", SKILL/"assets/example.json", "--bars", SKILL/"assets/example.csv"]
                if command == "run":
                    args.extend(["--out", self.root/"out"])
                with os.fdopen(writer, "wb") as pipe:
                    result = subprocess.run(args, cwd=self.root, stdout=pipe, stderr=subprocess.PIPE)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(json.loads(result.stderr)["error"], "IO")
                self.assertFalse((self.root/"out").exists())

    def test_validate_preserves_fresh_installation(self):
        import shutil

        copy = shutil.copytree(SKILL, self.root/"copy", ignore=shutil.ignore_patterns("__pycache__"))
        before = {p.relative_to(copy): p.read_bytes() for p in copy.rglob("*") if p.is_file()}
        result = subprocess.run(
            [sys.executable, "-E", copy/"scripts/backtest.py", "validate", "--config",
             copy/"assets/example.json", "--bars", copy/"assets/example.csv"],
            cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        after = {p.relative_to(copy): p.read_bytes() for p in copy.rglob("*") if p.is_file()}
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual(before, after)
