import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Verification(unittest.TestCase):
    def test_private_checkouts_are_optional_in_a_public_clone(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "scripts").mkdir()
            for item in ("projects.json", "scripts/catalog.py", "scripts/verify_portfolio.py"):
                shutil.copyfile(ROOT / item, root / item)
            # Keep one ordinary project and both uninstalled private adapters.
            data = json.loads((root / "projects.json").read_text())
            keep = {"mcp-cacti", "mcp-gem5", "mcp-verilog"}
            data["projects"] = [p for p in data["projects"] if p["path"] in keep]
            data["profiles"] = {}
            for project in data["projects"]:
                if project["path"] != "mcp-verilog":
                    project.update(local_only=True, github=None, visibility="private")
                project["guide"]["related"] = []
                project["verify_steps"] = [[sys.executable, "-V"]]
            (root / "projects.json").write_text(json.dumps(data))
            (root / "mcp-verilog").mkdir()
            for args, code, status in (([], 0, "SKIPPED"), (["--require", "mcp-gem5"], 1, "FAIL")):
                p = subprocess.run([sys.executable, "-B", "scripts/verify_portfolio.py",
                                    "--report", "check.json", *args], cwd=root, capture_output=True)
                self.assertEqual(p.returncode, code, p.stderr)
                result = json.loads((root / "check.json").read_text())
                self.assertEqual(result["projects"]["mcp-gem5"], status)
                self.assertEqual(result["projects"]["mcp-cacti"], "SKIPPED")
                Path(result["logs"], "mcp-verilog.log").unlink()
                Path(result["logs"]).rmdir()

    def test_incomplete_selection(self):
        for name, verdict in [
            ("rust-systems-track", "UNCONFIGURED"),
            ("cuda-gemm-optimization", "SKIPPED"),
        ]:
            with tempfile.TemporaryDirectory() as d:
                report = Path(d) / "result.json"
                p = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "scripts/verify_portfolio.py",
                        "--project",
                        name,
                        "--report",
                        str(report),
                    ],
                    cwd=ROOT,
                    capture_output=True,
                )
                self.assertEqual(p.returncode, 1)
                data = json.loads(report.read_text())
                self.assertFalse(data["success"])
                self.assertEqual(data["projects"][name], verdict)
                Path(data["logs"]).rmdir()

    def test_empty_selection(self):
        for extra in (
            ["--project", "unknown"],
            ["--family", "silicon", "--project", "agentic-asic"],
            ["--project", "agentic-asic", "--require", "mcp-yosys"],
        ):
            p = subprocess.run(
                [sys.executable, "-B", "scripts/verify_portfolio.py", *extra],
                cwd=ROOT,
                capture_output=True,
            )
            self.assertEqual(p.returncode, 2)
