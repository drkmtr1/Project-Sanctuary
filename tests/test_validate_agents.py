import shutil
import tempfile
import unittest
from pathlib import Path
from scripts.validate_agents import ROOT, validate


class RoutingConfigTests(unittest.TestCase):
    def test_repository_config(self):
        self.assertEqual(validate(ROOT), [])

    def test_reject_unsafe_or_unexpected_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / ".codex", root / ".codex")
            path = root / ".codex" / "config.toml"
            path.write_text('model_provider = "unexpected"\n' + path.read_text(encoding="utf-8"), encoding="utf-8")
            self.assertTrue(validate(root))

    def test_reject_missing_specialist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / ".codex", root / ".codex")
            (root / ".codex" / "agents" / "visual-specialist.toml").unlink()
            self.assertTrue(validate(root))

    def test_reject_invalid_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / ".codex", root / ".codex")
            (root / ".codex" / "config.toml").write_text("[broken", encoding="utf-8")
            self.assertTrue(validate(root))

    def test_reject_changed_role(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / ".codex", root / ".codex")
            path = root / ".codex" / "agents" / "engineering-specialist.toml"
            path.write_text(path.read_text(encoding="utf-8").replace("gpt-6.2-sol", "gpt-6.3-astra"), encoding="utf-8")
            self.assertTrue(validate(root))


if __name__ == "__main__":
    unittest.main()
