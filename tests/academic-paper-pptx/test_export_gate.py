import json
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"))
from deck_state import capture, freeze, save_new
import export_deck
from export_deck import export


class ExportGateTests(unittest.TestCase):
    def make_tree(self, root, html='<section class="slide" data-slide-id="s1">Evidence</section>'):
        source = root / "source"
        source.mkdir()
        (source / "deck.html").write_text(html, encoding="utf-8")
        converter = root / "converter"
        converter.mkdir()
        (converter / "package.json").write_text(
            json.dumps({"name": "dom-to-pptx", "version": "2.1.3"}), encoding="utf-8")
        (converter / "bin").mkdir()
        (converter / "bin" / "cli-exporter.js").write_text("", encoding="utf-8")
        receipt = root / "receipt.json"
        save_new(receipt, freeze(source, capture(source), "fixture approval"))
        return source, converter, receipt

    def test_unapproved_or_changed_source_blocks_converter(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root)
            (source / "deck.html").write_text(
                (source / "deck.html").read_text() + "Changed", encoding="utf-8")
            with patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "approved revision"):
                    export(source, receipt, converter, root / "out")
                run.assert_not_called()

    def test_wrong_converter_version_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root)
            (converter / "package.json").write_text(
                json.dumps({"name": "dom-to-pptx", "version": "9.9.9"}), encoding="utf-8")
            with patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "not pinned"):
                    export(source, receipt, converter, root / "out")
                run.assert_not_called()

    def test_external_resource_is_rejected_before_conversion(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(
                root, '<section class="slide" data-slide-id="s1"><img src="https://cdn.example/x.png"></section>')
            with patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "External network resources rejected"):
                    export(source, receipt, converter, root / "out")
                run.assert_not_called()

    def test_runtime_script_is_rejected_before_conversion(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(
                root, '<section class="slide" data-slide-id="s1"><script>fetch("https://evil.example")</script>ok</section>')
            with patch("export_deck.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "External network resources rejected"):
                    export(source, receipt, converter, root / "out")
                run.assert_not_called()

    def test_loopback_candidate_written_and_working_copy_intact(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, converter, receipt = self.make_tree(root)
            before = {p.relative_to(source).as_posix(): p.read_bytes() for p in source.rglob("*") if p.is_file()}

            def fake_run(cmd, **kwargs):
                # Simulate the CLI reading the authenticated loopback URL.
                self.assertTrue(cmd[2].startswith("http://127.0.0.1:"))
                self.assertIn("--browser-width", cmd)
                Path(cmd[cmd.index("--output") + 1]).write_bytes(b"pptx")
            with patch("export_deck.subprocess.run", side_effect=fake_run):
                result = export(source, receipt, converter, root / "out")
            self.assertEqual(result["converter_version"], "2.1.3")
            self.assertTrue(Path(result["export_audit"]).is_file())
            after = {p.relative_to(source).as_posix(): p.read_bytes() for p in source.rglob("*") if p.is_file()}
            self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
