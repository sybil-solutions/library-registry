import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check


class RegistryCheck(unittest.TestCase):
    def test_registry_is_valid(self):
        errors, count = check.check()
        self.assertEqual(errors, [])
        self.assertGreaterEqual(count, 121)

    def test_detects_tampered_artifact_digest(self):
        rows = sorted((ROOT / "registry/books").glob("*.json"))
        row = json.loads(rows[0].read_text())
        artifacts = json.loads((ROOT / "registry/artifacts.json").read_text())
        artifacts[row["id"]]["artifactSha256"] = "0" * 64
        original = check.load
        def fake(path):
            return artifacts if path.name == "artifacts.json" else original(path)
        check.load = fake
        try:
            errors, _ = check.check()
            self.assertTrue(any("does not match registry/artifacts.json" in error for error in errors))
        finally:
            check.load = original


if __name__ == "__main__":
    unittest.main()
