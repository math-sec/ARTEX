import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "recon_frontier.py"


class ReconFrontierTest(unittest.TestCase):
    def run_merge(self, root: Path, *args: str) -> dict:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *args], cwd=root, text=True, capture_output=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_scope_union_parameters_and_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scope.json").write_text('{"https://app.example.test": ["/api"]}')
            (root / "urls.txt").write_text(
                "https://app.example.test/api/users/1?token=SECRET&id=1\n"
                "https://app.example.test/api/users/2?id=2\n"
                "https://other.example.test/api/users/1\n"
                "https://app.example.test/apix/hidden\n"
                "https://app.example.test/api/%2e%2e/admin\n"
                '{"url":"https://app.example.test/api/users/1?debug=1","source_url":"https://app.example.test/static/app.js?token=SOURCESECRET","source_line":17,"source_offset":42,"traffic_id":"capture_7"}\n'
            )
            (root / "params.tsv").write_text("https://app.example.test/api/users/1\tdebug,role\n")
            (root / "live.txt").write_text(
                '{"url":"https://app.example.test/api/users/2?id=2","status_code":200,"traffic_id":"capture_8"}\n'
                "https://app.example.test/api/users/1?debug=1\n"
            )
            stats = self.run_merge(root, "--scope", "scope.json", "--source", "urls=urls.txt", "--live-source", "traffic=live.txt", "--params", "params.tsv", "--out", "result")
            self.assertEqual(stats["outside_scope"], 3)
            self.assertEqual(stats["unique_endpoints"], 2)
            self.assertIn("https://app.example.test/api/", (root / "result/arvore_dirs.txt").read_text())
            targets = (root / "result/param_targets.txt").read_text()
            self.assertIn("debug=FUZZ", targets)
            self.assertIn("token=FUZZ", targets)
            isolated = (root / "result/param_targets_single.txt").read_text().splitlines()
            self.assertIn("https://app.example.test/api/users/1?debug=FUZZ", isolated)
            self.assertIn("https://app.example.test/api/users/1?role=FUZZ", isolated)
            self.assertTrue(all("&" not in url for url in isolated))
            self.assertEqual(stats["unique_single_parameter_targets"], len(isolated))
            self.assertEqual(stats["unique_live_endpoints"], 1)
            self.assertEqual(stats["live_accepted_lines"], 1)
            self.assertEqual(stats["unverified_live_line"], 1)
            self.assertEqual((root / "result/endpoints_live.txt").read_text().splitlines(), ["https://app.example.test/api/users/2"])
            self.assertEqual((root / "result/param_targets_from_live.txt").read_text().splitlines(), ["https://app.example.test/api/users/2?id=FUZZ"])
            self.assertTrue((root / "result/arvore_dirs_from_live.txt").exists())
            self.assertNotIn("SECRET", "".join(p.read_text() for p in (root / "result").iterdir()))
            provenance = [json.loads(line) for line in (root / "result/provenance.jsonl").read_text().splitlines()]
            self.assertTrue(all(row["sha256"] and row["line"] for row in provenance))
            self.assertTrue(any(row["observed_live"] and row["source"] == "traffic" for row in provenance))
            self.assertTrue(any(row["observed_live"] and row["source_file"] == "live.txt" for row in provenance))
            self.assertTrue(any(row.get("source_url") == "https://app.example.test/static/app.js" and row.get("source_line") == 17 and row.get("source_offset") == 42 and row.get("traffic_id") == "capture_7" for row in provenance))

    def test_rejects_input_outside_task_directory(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as other:
            root = Path(directory)
            (root / "scope.json").write_text('{"https://app.example.test": ["/"]}')
            external = Path(other) / "urls.txt"
            external.write_text("https://app.example.test/\n")
            result = subprocess.run([sys.executable, str(SCRIPT), "--scope", "scope.json", "--source", f"urls={external}", "--out", "result"], cwd=root, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("outside task directory", result.stderr)


if __name__ == "__main__":
    unittest.main()
